"""Backups are only worth something if a restore is complete, so every test restores."""

import json
import os
import shutil
from unittest.mock import MagicMock
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from app import main as cli
from app.config import DatabaseSettings
from app.db import backup
from app.db.backup import BackupError, create_backup, restore_backup
from app.db.session import make_engine
from app.ea.client import EAClient
from app.ingestion.collector import Collector
from conftest import ROOT
from factories import match, player
from sqlalchemy import make_url, text

LEAGUE = "clubs/matches:leagueMatch"


@pytest.fixture
def databases(database_url):
    """Create empty databases next to the test database, and remove only those."""
    if shutil.which("pg_dump", path=os.environ.get("PG_BIN")) is None:
        if os.environ.get("CI"):
            pytest.fail("CI must provide pg_dump")
        pytest.skip("pg_dump was not found; set PG_BIN")
    server = make_engine(_url(database_url))
    created = []

    def create():
        name = f"clubmetrics_test_{uuid4().hex}"
        with server.connect().execution_options(isolation_level="AUTOCOMMIT") as connection:
            connection.execute(text(f'create database "{name}"'))
        created.append((name, make_engine(_url(make_url(database_url).set(database=name)))))
        return created[-1][1]

    yield create
    for name, engine in created:
        engine.dispose()
        with server.connect().execution_options(isolation_level="AUTOCOMMIT") as connection:
            connection.execute(text(f'drop database "{name}" with (force)'))
    server.dispose()


def _url(url):
    url = make_url(url).render_as_string(hide_password=False)
    return DatabaseSettings(_env_file=None, database_url=url).database_url.get_secret_value()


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
