"""Backups are only worth something if a restore is complete, so every test restores."""

import json
import os
import shutil
from datetime import UTC, datetime, timedelta
from pathlib import Path
from secrets import token_hex
from unittest.mock import MagicMock
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from app import main as cli
from app.api.server import create_app, require_reader
from app.config import AppSettings, Settings
from app.db import backup, offsite
from app.db.backup import BackupError, create_backup, restore_backup
from app.db.offsite import check_copies, create_sealed_backup, new_identity, opened
from app.db.roles import require_collector
from app.db.session import make_engine
from app.ea.client import EAClient
from app.ingestion.collector import Collector, record_baseline
from app.judging.classification import classify_club
from app.judging.evidence import configured_club
from conftest import ROOT, plain_url
from factories import CLUB_ID, match, player
from fastapi.testclient import TestClient
from sqlalchemy import make_url, text
from sqlalchemy.exc import DBAPIError
from test_hosted import login

LEAGUE = "clubs/matches:leagueMatch"


@pytest.fixture(autouse=True)
def client_programs():
    if shutil.which("pg_dump", path=os.environ.get("PG_BIN")) is None:
        if os.environ.get("CI"):
            pytest.fail("CI must provide pg_dump")
        pytest.skip("pg_dump was not found; set PG_BIN")


@pytest.fixture
def source(databases, ea, settings, clock):
    engine = databases()
    config = Config(ROOT / "alembic.ini")
    config.attributes["engine"] = engine
    command.upgrade(config, "head")
    ea.responses[LEAGUE] = [match(2, players={"501": player("Zoë 'x' \\ 名")}), match(1)]
    collect(engine, ea, settings, clock)
    ea.responses[LEAGUE][0]["clubs"]["1001"]["goals"] = "4"  # Leaves a revision behind.
    collect(engine, ea, settings, clock)
    return engine


def collect(engine, ea, settings, clock):
    client = EAClient("common-gen5", transport=ea.transport, sleep=lambda _: None)
    return Collector(engine, client, settings, clock=clock).run()


def test_a_restored_database_is_identical_and_can_go_on_collecting(
    source, databases, ea, settings, clock, tmp_path
):
    manifest = create_backup(source, tmp_path, clock.now)
    target = databases()
    report = restore_backup(target, manifest)
    assert report["rows"]["matches"] == 2 and report["rows"]["match_revisions"] == 1
    assert sorted(path.suffix for path in tmp_path.iterdir()) == [".dump", ".json"]

    ea.responses[LEAGUE] = [match(3), *ea.responses[LEAGUE]]
    clock.advance(600)
    result = collect(target, ea, settings, clock)
    # IDs continue after the restored rows, and nothing already stored is stored again.
    assert (result.status, result.matches_inserted, result.matches_updated) == ("success", 1, 0)


def test_a_backup_during_collection_is_consistent(
    source, databases, ea, settings, clock, tmp_path, monkeypatch
):
    original = backup._run

    def collect_first(*args):
        ea.responses[LEAGUE] = [match(3)]
        clock.advance(600)
        assert collect(source, ea, settings, clock).matches_inserted == 1
        original(*args)

    monkeypatch.setattr(backup, "_run", collect_first)
    manifest = create_backup(source, tmp_path, clock.now)
    monkeypatch.setattr(backup, "_run", original)
    assert restore_backup(databases(), manifest)["rows"]["matches"] == 2


def test_restore_never_touches_a_database_in_use(source, clock, tmp_path):
    manifest = create_backup(source, tmp_path, clock.now)
    with pytest.raises(BackupError, match="already has tables"):
        restore_backup(source, manifest)
    with source.connect() as connection:
        assert connection.scalar(text("select count(*) from matches")) == 2


def test_damage_and_differences_are_found(source, databases, clock, tmp_path):
    manifest = create_backup(source, tmp_path, clock.now)
    altered = json.loads(manifest.read_text())
    altered["tables"]["matches"]["md5"] = "0" * 32
    other = tmp_path / "altered.json"
    other.write_text(json.dumps(altered))
    with pytest.raises(BackupError, match="differ from the original: matches"):
        restore_backup(databases(), other)

    dump = manifest.with_suffix(".dump")
    dump.write_bytes(dump.read_bytes()[:-1] + b"\x00\x01")
    target = databases()
    with pytest.raises(BackupError, match="does not match its manifest"):
        restore_backup(target, manifest)
    with target.connect() as connection:
        assert connection.scalar(text("select to_regclass('matches')")) is None


def test_a_failed_backup_leaves_nothing_that_looks_usable(source, clock, tmp_path, monkeypatch):
    def fail(*_):
        raise BackupError("connection lost")

    monkeypatch.setattr(backup, "_run", fail)
    with pytest.raises(BackupError):
        create_backup(source, tmp_path, clock.now)
    assert list(tmp_path.iterdir()) == []


def test_commands_round_trip_without_a_club(source, databases, tmp_path, monkeypatch, capsys):
    target = databases()
    monkeypatch.chdir(tmp_path)  # Away from any private .env file.
    monkeypatch.delenv("EA_CLUB_ID", raising=False)
    monkeypatch.setenv("DATABASE_URL", source.url.render_as_string(hide_password=False))
    monkeypatch.delenv("RESTORE_DATABASE_URL", raising=False)
    assert cli.main(["backup", "copies"]) == 0
    manifest = json.loads(capsys.readouterr().out)["written"]
    assert cli.main(["restore", manifest]) == 2
    monkeypatch.setenv("RESTORE_DATABASE_URL", target.url.render_as_string(hide_password=False))
    assert cli.main(["restore", manifest]) == 0
    assert json.loads(capsys.readouterr().out)["rows"]["matches"] == 2
    assert cli.main(["restore", manifest]) == 1
    assert "already has tables" in capsys.readouterr().err


def test_client_programs_match_the_server_and_never_show_the_password(monkeypatch):
    seen = {}

    class Finished:
        returncode, stdout = 1, "pg_dump (PostgreSQL) 16.4"
        stderr = "first line\nDETAIL: a private row"

    def run(arguments, env=None, **_):
        if env:
            seen.update(arguments=arguments, password=env["PGPASSWORD"], ssl=env["PGSSLMODE"])
        return Finished

    monkeypatch.setattr(backup.shutil, "which", lambda program, **_: program)
    monkeypatch.setattr(backup.subprocess, "run", run)
    engine = MagicMock(url=make_url("postgresql+psycopg://u:secret@h/d?sslmode=require"))
    scalar = engine.connect.return_value.__enter__.return_value.scalar
    scalar.return_value = "17.2"
    with pytest.raises(BackupError, match="is version 16 but the server is 17"):
        backup._run(engine, "pg_dump", "--file=x")
    assert seen == {}
    scalar.return_value = "16.9 (Debian 16.9-1)"
    with pytest.raises(BackupError) as raised:
        backup._run(engine, "pg_dump", "--file=x")
    assert "private row" not in str(raised.value)
    assert (seen["password"], seen["ssl"]) == ("secret", "require")
    assert not any("secret" in argument for argument in seen["arguments"])


def test_restore_checks_outside_the_search_path(source, databases, clock, tmp_path):
    manifest = create_backup(source, tmp_path, clock.now)
    target = databases()
    with target.begin() as connection:
        connection.exec_driver_sql("create schema existing")
        connection.exec_driver_sql("create table existing.data (id int)")
    with pytest.raises(BackupError, match="already has tables"):
        restore_backup(target, manifest)
    with target.connect() as connection:
        assert connection.scalar(text("select to_regclass('matches')")) is None


def test_a_concurrent_backup_cannot_take_over_the_partial_file(source, clock, tmp_path):
    path = tmp_path / f"clubmetrics-{clock.now:%Y%m%dT%H%M%SZ}.partial"
    path.write_bytes(b"busy")
    with pytest.raises(BackupError, match="in progress"):
        create_backup(source, tmp_path, clock.now)
    assert path.read_bytes() == b"busy"


def test_ids_that_would_be_reused_are_found(source, databases, clock, tmp_path, monkeypatch):
    manifest = create_backup(source, tmp_path, clock.now)
    original = backup._run

    def lose_a_sequence(engine, *arguments):
        original(engine, *arguments)
        with engine.begin() as connection:
            connection.exec_driver_sql("select setval('matches_id_seq', 1)")

    monkeypatch.setattr(backup, "_run", lose_a_sequence)
    with pytest.raises(BackupError, match="reuse IDs in: matches"):
        restore_backup(databases(), manifest)


# --- Encrypted copies ---------------------------------------------------------------------


@pytest.fixture
def key(tmp_path):
    file = tmp_path / "key.txt"
    return file, new_identity(file)


def test_only_the_key_opens_an_encrypted_copy(source, databases, clock, tmp_path, key):
    file, recipient = key
    with pytest.raises(BackupError, match="already exists"):
        new_identity(file)  # A second key in its place would orphan every copy.
    copies = tmp_path / "copies"
    report = create_sealed_backup(source, copies, recipient, clock.now)
    copy = next(copies.glob("*.age"))
    assert {path.suffix for path in copies.iterdir()} == {".age", ".sha256"}  # Nothing readable.
    assert b"PGDMP" not in copy.read_bytes() and b"schema_version" not in copy.read_bytes()

    with opened(copy, file, report["sha256"]) as manifest:
        private = manifest.parent
        assert restore_backup(databases(), manifest)["rows"]["matches"] == 2
    assert not private.exists()

    other = tmp_path / "other.txt"
    new_identity(other)
    with pytest.raises(BackupError, match="another key"), opened(copy, other):
        pass
    with pytest.raises(BackupError, match="unusable identity"), opened(copy, copy):
        pass
    # Anyone with the public recipient can make a copy that opens. The receipt tells them apart.
    forged = create_sealed_backup(source, tmp_path / "forged", recipient, clock.now)
    with (
        pytest.raises(BackupError, match="does not match the given checksum"),
        opened(tmp_path / "forged" / copy.name, file, report["sha256"]),
    ):
        pass
    assert forged["sha256"] != report["sha256"]
    copy.write_bytes(copy.read_bytes()[:-1] + b"\x00")
    with pytest.raises(BackupError, match="damaged"), opened(copy, file):
        pass


def test_a_failed_encrypted_backup_leaves_nothing(source, clock, tmp_path, key, monkeypatch):
    copies, staged = tmp_path / "copies", []
    with pytest.raises(BackupError, match="not an age public key"):
        create_sealed_backup(source, copies, "age1nonsense", clock.now)

    def fail(engine, folder, now):
        staged.append(folder)
        (folder / "readable").write_text("private")
        raise BackupError("connection lost")

    monkeypatch.setattr(offsite, "create_backup", fail)
    with pytest.raises(BackupError, match="connection lost"):
        create_sealed_backup(source, copies, key[1], clock.now)
    assert not list(copies.iterdir()) and not staged[0].exists()


def test_copies_are_checked_where_they_are_kept(tmp_path):
    now, day = datetime(2027, 1, 3, 12, tzinfo=UTC), timedelta(days=1)
    away, receipts = tmp_path / "away", tmp_path / "receipts"
    away.mkdir()
    receipts.mkdir()

    def problems(**changes):
        given = {"receipts": receipts, "now": now, "max_age": day, "keep": 2} | changes
        return check_copies(away, **given)["problems"]

    assert problems()[0] == "there is no verified copy"
    names = [f"clubmetrics-2027010{n}T060000Z.tar.age" for n in (2, 3)]
    for name in names:
        (away / name).write_bytes(name.encode())
        digest = backup.file_digest(away / name)
        (receipts / f"{name}.sha256").write_text(f"{digest}  {name}\n")
    assert problems() == []
    assert "newest verified copy is from 2027-01-03" in problems(now=now + day)[0]
    assert "fewer than 3" in problems(keep=3)[0]
    (receipts / "clubmetrics-20270104T060000Z.tar.age.sha256").write_text("x")
    assert problems() == ["clubmetrics-20270104T060000Z.tar.age did not arrive"]
    (receipts / "clubmetrics-20270104T060000Z.tar.age.sha256").unlink()
    (away / names[1]).write_bytes(b"replaced")
    assert problems()[0] == f"{names[1]} differs from its receipt"
    (receipts / f"{names[1]}.sha256").unlink()
    assert problems()[0] == f"{names[1]} has no receipt"


def test_commands_for_encrypted_copies(source, databases, tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    beats = []
    monkeypatch.setattr(cli, "beat", beats.append)
    monkeypatch.setenv("BACKUP_HEARTBEAT_URL", "https://monitor.test/backup")
    monkeypatch.setenv("DATABASE_URL", source.url.render_as_string(hide_password=False))
    assert cli.main(["backup-key", "key.txt"]) == 0
    monkeypatch.setenv("BACKUP_RECIPIENT", capsys.readouterr().out.rsplit("=", 1)[1].strip())
    assert cli.main(["backup", "copies", "--receipts", "receipts"]) == 0
    report = json.loads(capsys.readouterr().out)
    check = ["backup-check", "copies", "--receipts", "receipts"]
    assert cli.main(check) == 1 and beats == []  # One copy is not enough.
    assert cli.main([*check, "--keep", "1"]) == 0 and beats == ["https://monitor.test/backup"]
    monkeypatch.setenv(
        "RESTORE_DATABASE_URL", databases().url.render_as_string(hide_password=False)
    )
    capsys.readouterr()
    with pytest.raises(SystemExit):
        cli.main(["restore", report["written"]])
    arguments = ["restore", report["written"], "--identity", "key.txt", "--sha256"]
    assert cli.main([*arguments, "0" * 64]) == 1
    assert cli.main([*arguments, report["sha256"]]) == 0


@pytest.mark.parametrize("recipient", [None, "", "  ", " , ", "age1nonsense"])
def test_a_copy_that_leaves_this_computer_is_never_readable(
    source, key, tmp_path, monkeypatch, capsys, recipient
):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("DATABASE_URL", plain_url(source.url))
    monkeypatch.delenv("BACKUP_RECIPIENT", raising=False)
    if recipient is not None:
        monkeypatch.setenv("BACKUP_RECIPIENT", recipient)
    before = set(tmp_path.iterdir())
    assert cli.main(["backup", "outbound", "--receipts", "receipts"]) != 0
    assert "BACKUP_RECIPIENT" in capsys.readouterr().err
    assert set(tmp_path.iterdir()) == before  # Not even a folder.
    # A copy for this computer needs no key, but a key that was meant to be there does count.
    assert (cli.main(["backup", "local"]) == 0) == (recipient is None)
    assert (tmp_path / "local").exists() == (recipient is None)

    monkeypatch.setenv("BACKUP_RECIPIENT", key[1])
    assert cli.main(["backup", "outbound", "--receipts", "receipts"]) == 0
    [copy] = (tmp_path / "outbound").iterdir()
    assert copy.name.endswith(".tar.age") and b"PGDMP" not in copy.read_bytes()
    assert [path.name for path in (tmp_path / "receipts").iterdir()] == [f"{copy.name}.sha256"]


def test_a_run_removes_only_its_own_unfinished_copy(source, clock, tmp_path, key, monkeypatch):
    copies = tmp_path / "copies"
    copies.mkdir()
    busy = copies / f"clubmetrics-{clock.now:%Y%m%dT%H%M%SZ}.tar.partial"
    busy.write_bytes(b"busy")
    with pytest.raises(BackupError, match="in progress"):
        create_sealed_backup(source, copies, key[1], clock.now)
    assert [path.read_bytes() for path in copies.iterdir()] == [b"busy"]
    busy.unlink()
    # A finished copy survives a second run in the same second, and so does its receipt.
    create_sealed_backup(source, copies, key[1], clock.now)
    finished = {path: path.read_bytes() for path in copies.iterdir()}
    with pytest.raises(BackupError, match="already exists"):
        create_sealed_backup(source, copies, key[1], clock.now)
    assert {path: path.read_bytes() for path in copies.iterdir()} == finished


def test_recovery_drill(source, databases, ea, settings, clock, tmp_path, key):
    """From a copy alone to a working archive: logins, collection, application, privacy."""
    classify_club(source, configured_club(source, settings), clock.now)
    with login(source, "backup") as reader:
        report = create_sealed_backup(reader, tmp_path / "copies", key[1], clock.now)
        with pytest.raises(DBAPIError), reader.begin() as connection:
            connection.exec_driver_sql("update matches set raw = '{}'")
    ea.requests.clear()

    target = databases()
    with opened(next((tmp_path / "copies").glob("*.age")), key[0], report["sha256"]) as manifest:
        assert restore_backup(target, manifest)["seconds"] >= 0
    config = Config(ROOT / "alembic.ini")
    config.attributes["engine"] = target
    command.upgrade(config, "head")
    command.check(config)
    with login(target, "collector") as collector, login(target, "reader") as reader:
        require_collector(collector)  # Includes the trigger that protects manual evidence.
        require_reader(reader)
        restored = Settings(
            _env_file=None, database_url=plain_url(collector.url), ea_club_id=CLUB_ID
        )
        ea.responses[LEAGUE] = [match(3), *ea.responses[LEAGUE]]
        clock.advance(5400)
        assert collect(collector, ea, restored, clock).matches_inserted == 1
        classify_club(collector, configured_club(collector, restored), clock.now)

        # Holds and withdrawals are settings. They have to be restored next to the database.
        private = AppSettings(
            _env_file=None,
            APP_DATABASE_URL=plain_url(reader.url),
            ea_club_id=CLUB_ID,
            app_hidden_players="502",
            app_hold_after=datetime(2026, 9, 1, tzinfo=UTC),
        )
        client = TestClient(create_app(reader, private), base_url="http://127.0.0.1")
        assert client.get("/api/overview").status_code == 200
        assert "502" not in [player["id"] for player in client.get("/api/players").json()]
        assert client.get("/api/players/502").status_code == 404
        appearances = client.get("/api/players/501").json()["appearances"]
        assert appearances and all(a["appearance"]["held"] for a in appearances)


def test_upgrade_drill(databases, ea, settings, clock, tmp_path, key):
    """The hosted archive's way from 0003: an owner without superuser rights, a collector with
    the old broad grants, a sealed copy that is restored first, and no row changed by any step."""

    def migrate(engine, revision="head"):
        config = Config(ROOT / "alembic.ini")
        config.attributes["engine"] = engine
        command.upgrade(config, revision)

    def contents(engine):
        with engine.connect() as connection:
            tables = backup._fingerprints(connection)
        return {name: table for name, table in tables.items() if name != "alembic_version"}

    def cycle(engine, *matches):
        ea.responses[LEAGUE] = list(matches)
        clock.advance(5400)
        result = collect(engine, ea, settings, clock)
        classify_club(engine, configured_club(engine, settings), clock.now)
        return result

    admin = databases()
    owner_role, old_role = (f"{name}_{uuid4().hex[:8]}" for name in ("owner", "collector"))
    password = f"Aa1-{token_hex(16)}"
    with admin.begin() as connection:
        connection.exec_driver_sql(
            f"create role {owner_role} login createrole nosuperuser password '{password}'"
        )
        connection.exec_driver_sql(
            f'alter database "{admin.url.database}" owner to {owner_role};'
            f"grant all on schema public to {owner_role}"
        )
    owner = make_engine(plain_url(admin.url.set(username=owner_role, password=password)))
    writer = make_engine(plain_url(admin.url.set(username=old_role, password=password)))
    try:
        migrate(owner, "0003")
        with owner.begin() as connection:
            connection.exec_driver_sql(
                f"create role {old_role} login noinherit password '{password}'"
            )
            connection.exec_driver_sql(
                "grant select, insert, update on all tables in schema public to " + old_role
            )
            connection.exec_driver_sql(
                "grant usage on all sequences in schema public to " + old_role
            )
        assert cycle(writer, match(2), match(1)).matches_inserted == 2
        record_baseline(owner, settings, {"season": 1}, clock.now)
        with owner.begin() as connection:  # Rows of the time when opponents were looked up.
            connection.exec_driver_sql(
                "insert into opponent_snapshots (club_match_id, observed_at, raw) "
                "select min(id), now(), '{}' from club_matches"
            )
        assert cycle(writer, match(2, goals=(6, 2)), match(1)).matches_updated == 1
        before = contents(owner)
        for table in ("match_revisions", "opponent_snapshots", "match_classifications"):
            assert before[table]["rows"], table

        with login(owner, "backup") as reader:
            report = create_sealed_backup(
                reader, tmp_path / "copies", key[1], clock.now, tmp_path / "receipts"
            )
        restored = databases()
        with opened(Path(report["written"]), key[0], report["sha256"]) as manifest:
            assert restore_backup(restored, manifest)["schema_version"] == "0003"
        for engine in (restored, owner):
            assert contents(engine) == before
            migrate(engine)
            assert contents(engine) == before

        with pytest.raises(PermissionError):
            require_collector(writer)
        script = (ROOT / "scripts/collector_role.sql").read_text(encoding="utf-8")
        for _ in range(2):  # Repeating it changes nothing.
            with owner.begin() as connection:
                connection.exec_driver_sql(script.replace("clubmetrics_collector", old_role))
            require_collector(writer)
        assert contents(owner) == before
        with pytest.raises(DBAPIError):
            record_baseline(writer, settings, {"season": 2}, clock.now)
        with login(owner, "reader") as reader:
            require_reader(reader)
        assert cycle(writer, match(3), match(2, goals=(6, 2)), match(1)).matches_inserted == 1
        assert contents(owner)["opponent_snapshots"] == before["opponent_snapshots"]
    finally:
        for engine in (writer, owner):
            engine.dispose()
        with admin.begin() as connection:
            for role in (old_role, owner_role):
                if connection.scalar(text("select to_regrole(:r) is not null"), {"r": role}):
                    connection.exec_driver_sql(f"reassign owned by {role} to current_user")
                    connection.exec_driver_sql(f"drop owned by {role}")
                    connection.exec_driver_sql(f"drop role {role}")
