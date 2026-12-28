"""Backups that can prove they were restored completely.

`pg_dump` and a fingerprint of every table read the same database snapshot, so a backup may
run during collection. A restore recomputes the fingerprints. Nothing here deletes a backup.
"""

import hashlib
import json
import os
import re
import shutil
import subprocess
import time
from datetime import datetime
from pathlib import Path
from typing import Any

from sqlalchemy import Connection, Engine, inspect, text

FORMAT = 1


class BackupError(Exception):
    """The backup or restore cannot be trusted."""


def create_backup(engine: Engine, folder: Path, now: datetime) -> Path:
    """Write a dump and its manifest, and return the manifest's path."""
    folder.mkdir(parents=True, exist_ok=True)
    name = f"clubmetrics-{now:%Y%m%dT%H%M%SZ}"
    dump, manifest = folder / f"{name}.dump", folder / f"{name}.json"
    partial = dump.with_suffix(".partial")
    try:
        partial.touch(exist_ok=False)
    except FileExistsError:
        raise BackupError(f"{name} already in progress") from None
    try:
        if dump.exists() or manifest.exists():
            raise BackupError(f"{name} already exists")
        with engine.connect().execution_options(isolation_level="REPEATABLE READ") as connection:
            snapshot = connection.scalar(text("select pg_export_snapshot()"))
            tables = _fingerprints(connection)
            version = connection.scalar(text("select version_num from alembic_version"))
            schema = connection.scalar(text("select current_schema()"))
            _run(
                engine,
                "pg_dump",
                "--format=custom",
                "--no-owner",
                "--no-privileges",
                f"--schema={schema}",  # Hosts keep their own objects in other schemas.
                f"--snapshot={snapshot}",
                f"--file={partial}",
            )
        # The manifest is written last: a dump without one is unfinished.
        partial.rename(dump)
        manifest.write_text(
            json.dumps(
                {
                    "format": FORMAT,
                    "created_at": now.isoformat(),
                    "dump": dump.name,
                    "sha256": file_digest(dump),
                    "schema": schema,
                    "schema_version": version,
                    "tables": tables,
                },
                indent=2,
            ),
            encoding="utf-8",
        )
    finally:
        partial.unlink(missing_ok=True)
    return manifest


def restore_backup(engine: Engine, manifest: Path) -> dict[str, Any]:
    """Restore into an empty database and compare every table with the original."""
    started = time.monotonic()
    try:
        expected = json.loads(manifest.read_text(encoding="utf-8"))
        dump = manifest.parent / Path(expected["dump"]).name
        if expected["format"] != FORMAT or file_digest(dump) != expected["sha256"]:
            raise BackupError("the dump does not match its manifest")
        tables, schema = expected["tables"], expected["schema"]
    except (OSError, KeyError, TypeError, ValueError) as exc:
        raise BackupError(f"unusable manifest or dump: {type(exc).__name__}") from None
    with engine.connect() as connection:
        if schema != connection.scalar(text("select current_schema()")):
            raise BackupError("the target schema differs from the source")
        occupied = connection.scalar(
            text("""
            select exists (
                select 1 from pg_class c join pg_namespace n on c.relnamespace = n.oid
                where n.nspname !~ '^pg_' and n.nspname <> 'information_schema'
                and c.relkind in ('r','p','f','m','v','S')
            )
        """)
        )
        if occupied:
            raise BackupError("the target database already has tables; restore into an empty one")
    _run(
        engine,
        "pg_restore",
        "--no-owner",
        "--no-privileges",
        "--single-transaction",
        "--exit-on-error",
        f"--schema={schema}",  # Its contents only. The schema itself already exists.
        f"--dbname={engine.url.database}",
        str(dump),
    )
    with engine.connect() as connection:
        restored = _fingerprints(connection)
    if restored != tables:
        different = sorted(
            name for name in {*restored, *tables} if restored.get(name) != tables.get(name)
        )
        raise BackupError(f"restored tables differ from the original: {', '.join(different)}")
    if behind := _exhausted_sequences(engine):
        raise BackupError(f"new rows would reuse IDs in: {', '.join(behind)}")
    return {
        "restored": dump.name,
        "created_at": expected["created_at"],
        "schema_version": expected["schema_version"],
        "rows": {name: table["rows"] for name, table in tables.items()},
        "seconds": round(time.monotonic() - started, 1),
    }


def _exhausted_sequences(engine: Engine) -> list[str]:
    """Tables whose next ID would collide with a restored row."""
    with engine.connect() as connection:
        owned = connection.execute(
            text("""
            select t.relname, a.attname, s.relname from pg_depend d
            join pg_class s on s.oid = d.objid and s.relkind = 'S'
            join pg_class t on t.oid = d.refobjid
            join pg_attribute a on a.attrelid = t.oid and a.attnum = d.refobjsubid
            where d.classid = 'pg_class'::regclass and d.deptype in ('a', 'i')
            and t.relnamespace = current_schema()::regnamespace order by 1
        """)
        ).all()
        return [
            table
            for table, column, sequence in owned
            if connection.scalar(
                text(
                    "select last_value < highest or (last_value = highest and not is_called) "
                    f'from "{sequence}", (select max("{column}") as highest from "{table}") as t'
                )
            )
        ]


def _tables(engine: Engine | Connection) -> list[str]:
    return sorted(inspect(engine).get_table_names())


def _fingerprints(connection: Connection) -> dict[str, dict[str, Any]]:
    """Row count and content hash per table, independent of physical row order."""
    connection.execute(text("set local timezone = 'UTC'"))
    found = {}
    for table in _tables(connection):
        rows, digest = connection.execute(
            text(
                "select count(*), md5(coalesce(string_agg(h, '' order by h), '')) "
                f'from (select md5(t::text) as h from "{table}" as t) as hashed'
            )
        ).one()
        found[table] = {"rows": rows, "md5": digest}
    return found


def _run(engine: Engine, program: str, *arguments: str) -> None:
    """Run a PostgreSQL client program. The password never appears among its arguments."""
    folder = os.environ.get("PG_BIN")
    path = shutil.which(program, path=folder) if folder else shutil.which(program)
    if path is None:
        raise BackupError(f"{program} was not found; set PG_BIN to PostgreSQL's bin folder")
    with engine.connect() as connection:
        server = connection.scalar(text("show server_version")).split(".")[0]
    stated = subprocess.run([path, "--version"], capture_output=True, text=True).stdout
    client = re.search(r"\) (\d+)", stated)
    if client is None or client[1] != server:
        # Older programs refuse newer servers. Newer ones restore settings that older reject.
        found = client[1] if client else "unknown"
        raise BackupError(f"{program} is version {found} but the server is {server}; set PG_BIN")
    url = engine.url
    # SQLAlchemy can override the URL authority from the query string. Never send
    # pg_restore to a different target from the connection checked for emptiness.
    options = ("sslmode", "sslrootcert", "channel_binding")
    if not url.database or "=" in url.database or set(url.query).difference(options):
        raise BackupError("use a direct database URL with only supported TLS options")
    environment = os.environ | {
        "PGHOST": url.host or "",
        "PGPORT": str(url.port or 5432),
        "PGUSER": url.username or "",
        "PGPASSWORD": str(url.password or ""),
        "PGDATABASE": url.database or "",
        "PGCONNECT_TIMEOUT": "15",
    }
    for option in options:
        if value := url.query.get(option):
            environment[f"PG{option.upper().replace('_', '')}"] = str(value)
    finished = subprocess.run(
        [path, "--no-password", *arguments],
        env=environment,
        capture_output=True,
        text=True,
        errors="replace",
    )
    if finished.returncode:
        # Restore errors can quote rows. Only the first line says what went wrong.
        reason = (finished.stderr.strip().splitlines() or ["no message"])[0]
        raise BackupError(f"{program} failed: {reason}")


def file_digest(path: Path) -> str:
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()
