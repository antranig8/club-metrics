"""The hosted application and its scheduler. Nobody reads anything without their own key."""

import json
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from secrets import token_hex
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from app import main as cli
from app.api.access import SESSION, Access, new_key, parse_people
from app.api.server import HEADERS, SHARED, create_app, require_reader
from app.config import SYNTHETIC, HostedSettings, Settings
from app.db.models import Club
from app.db.session import make_engine
from conftest import ROOT, plain_url
from factories import CLUB_ID
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session
from test_api import drop_role
from test_scripts import load

HOST = "club.vercel.test"
SITE = {"Origin": f"https://{HOST}"}
SECRET = "s" * 32
OWNER_KEY, OWNER = new_key()
MEMBER_KEY, MEMBER = new_key()
PEOPLE = f"ada:owner:{OWNER} bo:member:{MEMBER}"
NOW = datetime(2026, 12, 1, tzinfo=UTC)

ENVIRONMENT = {
    "APP_DATABASE_URL": "postgresql://reader:hidden@db.test/x?sslmode=require&channel_binding=require",
    "APP_PEOPLE": PEOPLE,
    "APP_SESSION_SECRET": SECRET,
    "EA_CLUB_ID": CLUB_ID,
    "EA_GAME_EDITION": SYNTHETIC,
    "VERCEL_ENV": "production",
    "VERCEL_URL": "club-abc.vercel.test",
    "VERCEL_PROJECT_PRODUCTION_URL": HOST,
}


@pytest.fixture
def environment(monkeypatch):
    def configure(**changes):
        for name in ("DATABASE_URL", "APP_PRIVATE_APPROVED", "APP_LOGIN"):
            monkeypatch.delenv(name, raising=False)
        for name, value in (ENVIRONMENT | changes).items():
            if value is None:
                monkeypatch.delenv(name, raising=False)
            else:
                monkeypatch.setenv(name, value)
        return HostedSettings()

    return configure


@pytest.fixture
def hosted(environment):
    def open_app(engine=None, people=PEOPLE, clock=lambda: NOW, check=None):
        settings = environment()
        app = create_app(
            engine or make_engine(settings.database_url.get_secret_value()),
            settings,
            access=Access(parse_people(people), SECRET),
            hosts=settings.hosts,
            clock=clock,
            check_database=check,
        )
        return TestClient(app, base_url=f"https://{HOST}", raise_server_exceptions=False)

    return open_app


def sign_in(client, key):
    response = client.post("/api/session", json={"key": key}, headers=SITE)
    assert response.status_code == 204, response.text
    return response


# --- Access ------------------------------------------------------------------------------


def test_every_address_with_data_needs_a_login(hosted):
    client = hosted()
    paths = [path.format(match_id="1", player_id="1") for path in client.app.openapi()["paths"]]
    assert len(paths) == 8
    for path in paths:
        response = client.get(path)
        if path == "/api/session":
            assert response.json() == {
                "login": True, "name": None, "role": None, "synthetic": True,
            }  # fmt: skip
        else:
            assert (response.status_code, response.json()) == (401, {"detail": "sign in first"})


def test_a_member_sees_the_club_and_only_an_owner_sees_individuals(hosted):
    client = hosted()
    sign_in(client, MEMBER_KEY)
    assert client.get("/api/session").json()["role"] == "member"
    assert client.get("/api/statistics").status_code == 200
    for path in ("/api/players", "/api/squad", "/api/players/501", "/api/matches/9000001"):
        assert client.get(path).status_code == 403
    sign_in(client, OWNER_KEY)
    # No such database exists, which proves that the request got past the role.
    assert client.get("/api/players").json() == {"detail": "the database is unavailable"}


def test_only_the_exact_key_signs_in(hosted):
    client = hosted()
    for key in ("", "cm_", OWNER, OWNER_KEY[:-1], OWNER_KEY + "A", new_key()[0], "é" * 46):
        response = client.post("/api/session", json={"key": key}, headers=SITE)
        assert response.status_code == 401 and "set-cookie" not in response.headers
    assert client.post("/api/session", json={"key": "x" * 101}, headers=SITE).status_code == 422


def test_the_cookie_is_kept_from_scripts_and_other_sites(hosted):
    client = hosted()
    cookie = sign_in(client, OWNER_KEY).headers["set-cookie"].lower()
    assert cookie.startswith("__host-")
    for attribute in ("; secure", "; httponly", "; samesite=strict", "; path=/"):
        assert attribute in cookie
    assert "domain" not in cookie and OWNER_KEY.lower() not in cookie
    assert client.delete("/api/session", headers=SITE).status_code == 204
    assert client.get("/api/statistics").status_code == 401


def test_a_session_ends_with_time_or_any_change_to_the_person(hosted):
    access = Access(parse_people(PEOPLE), SECRET)
    value = access.sign_in(MEMBER_KEY, NOW)
    assert access.person(value, NOW + SESSION - timedelta(seconds=1)).name == "bo"
    assert access.person(value, NOW + SESSION) is None
    name, expires, signature = value.split(".")
    for forged in (
        None,
        "",
        "bo",
        "bo..",
        f"ada.{expires}.{signature}",
        f"{name}.{int(expires) + 1}.{signature}",
        f"{name}.{expires}.",
        f"{name}.{expires}.é",
        f"{name}.-1.{signature}",
        f"{name}.².{signature}",
    ):
        assert access.person(forged, NOW) is None
    for people, secret in (
        (f"ada:owner:{OWNER}", SECRET),  # Removed.
        (f"ada:owner:{OWNER} bo:owner:{MEMBER}", SECRET),  # Another role.
        (f"ada:owner:{OWNER} bo:member:{new_key()[1]}", SECRET),  # Another key.
        (PEOPLE, "t" * 32),
    ):
        assert Access(parse_people(people), secret).person(value, NOW) is None


def test_other_sites_cannot_use_a_session(hosted):
    client = hosted()
    sign_in(client, OWNER_KEY)
    for headers in (
        {"Origin": "https://evil.vercel.test"},
        {"Origin": f"http://{HOST}"},
        {"Origin": "null"},
        {"Sec-Fetch-Site": "cross-site"},
        {"Sec-Fetch-Site": "same-site", "Sec-Fetch-Mode": "cors"},
        {"Sec-Fetch-Site": "cross-site", "Sec-Fetch-Mode": "navigate"},
    ):
        assert client.get("/api/statistics", headers=headers).status_code == 403
    for method in ("post", "delete"):
        assert getattr(client, method)("/api/session").status_code == 403  # No origin at all.
    for host in ("evil.test", f"{HOST}.evil.test", "127.0.0.1"):
        assert client.get("/api/session", headers={"Host": host}).status_code == 400


def test_only_reading_is_possible_beyond_signing_in(hosted):
    client = hosted()
    sign_in(client, OWNER_KEY)
    for path, operations in client.app.openapi()["paths"].items():
        allowed = {"get", "post", "delete"} if path == "/api/session" else {"get"}
        assert operations.keys() == allowed


def test_people_are_checked():
    for people in ("", f"bo:member:{MEMBER}", "ada:owner:short", f"Ada:owner:{OWNER}",
                   f"ada:admin:{OWNER}", f"ada:owner:{OWNER} ada:member:{MEMBER}",
                   f"ada:owner:{OWNER} bo:member:{OWNER}"):  # fmt: skip
        with pytest.raises(ValueError):
            parse_people(people)


def test_the_key_command_prints_what_the_configuration_accepts(capsys):
    assert cli.main(["key", "ada", "--role", "owner"]) == 0
    lines = capsys.readouterr().out.split()
    [key] = [line for line in lines if line.startswith("cm_")]
    access = Access(parse_people(lines[-1]), SECRET)
    assert access.person(access.sign_in(key, NOW), NOW).role == "owner"
    assert cli.main(["key", "Real Name"]) == 2


# --- Configuration -----------------------------------------------------------------------


def test_unsafe_settings_keep_the_application_from_starting(environment):
    environment()
    plain = "postgresql://reader:hidden@db.test/x"
    for changes in (
        {"APP_DATABASE_URL": plain},
        {"APP_DATABASE_URL": f"{plain}?sslmode=require"},
        {"APP_DATABASE_URL": f"{plain}?sslmode=prefer&channel_binding=require"},
        {"APP_DATABASE_URL": None, "DATABASE_URL": ENVIRONMENT["APP_DATABASE_URL"]},
        {"APP_PEOPLE": None},
        {"APP_SESSION_SECRET": None},
        {"APP_SESSION_SECRET": "short"},
        {"APP_LOGIN": "none"},
        {"APP_LOGIN": ""},
        {"VERCEL_ENV": None},
        {"VERCEL_URL": ""},
        # Private data needs a recorded approval, and never belongs in a preview.
        {"EA_GAME_EDITION": "fc27"},
        {"EA_GAME_EDITION": None},
        {
            "EA_GAME_EDITION": "fc27",
            "APP_PRIVATE_APPROVED": "2027-01-10",
            "VERCEL_ENV": "preview",
        },
    ):
        with pytest.raises(ValidationError) as failure:
            environment(**changes)
        assert "hidden" not in str(failure.value) and OWNER not in str(failure.value)
    assert environment(EA_GAME_EDITION="fc27", APP_PRIVATE_APPROVED="2027-01-10")


def test_a_preview_does_not_answer_for_production(environment):
    assert HOST in environment().hosts
    assert HOST not in environment(VERCEL_ENV="preview").hosts


def test_the_entry_point_builds_from_the_environment(environment):
    settings = environment()
    from app.api import hosted

    for app in (hosted.app, hosted.build(settings)):
        client = TestClient(app, base_url=f"https://{HOST}")
        assert client.get("/api/session").json()["login"]
        assert client.get("/api/overview").status_code == 401


def test_leaving_the_login_to_vercel_is_a_choice_and_keeps_the_other_checks(environment):
    settings = environment(APP_LOGIN="vercel", APP_PEOPLE=None, APP_SESSION_SECRET=None)
    from app.api import hosted

    client = TestClient(hosted.build(settings), base_url=f"https://{HOST}")
    session = client.get("/api/session").json()
    assert (session["login"], session["role"]) == (False, "owner")
    assert client.post("/api/session", json={"key": OWNER_KEY}, headers=SITE).status_code == 405
    for headers in ({"Origin": "https://evil.test"}, {"Sec-Fetch-Site": "cross-site"}):
        assert client.get("/api/session", headers=headers).status_code == 403
    assert client.get("/api/session", headers={"Host": "evil.test"}).status_code == 400


def test_only_a_public_site_lets_visitors_share_answers(environment):
    from app.api import hosted

    kept = {}
    for login in ("vercel", "public"):
        settings = environment(APP_LOGIN=login, APP_PEOPLE=None, APP_SESSION_SECRET=None)
        client = TestClient(hosted.build(settings), base_url=f"https://{HOST}")
        answer = client.get("/api/session")
        kept[login] = answer.headers["cache-control"]
        assert "noindex" in answer.headers["x-robots-tag"]
        # Failures and refusals are never kept, and nothing can be written.
        failed = client.get("/api/overview")
        refused = client.get("/api/session", headers={"Sec-Fetch-Site": "cross-site"})
        assert (failed.status_code, refused.status_code) == (503, 403)
        assert {r.headers["cache-control"] for r in (failed, refused)} == {"no-store"}
        assert client.post("/api/session", json={"key": "x"}, headers=SITE).status_code == 405
    assert kept == {"vercel": "no-store", "public": SHARED}
    with pytest.raises(ValueError):
        create_app(None, settings, access=Access(parse_people(PEOPLE), SECRET), public=True)


def test_the_client_gets_the_same_protective_headers_as_the_data():
    config = json.loads((ROOT / "vercel.json").read_text(encoding="utf-8"))
    [rule] = config["services"]["frontend"]["headers"]
    static = {header["key"]: header["value"] for header in rule["headers"]}
    assert rule["source"] == "/(.*)"
    # The files hold no data, so they alone may be cached.
    assert static == {k: v for k, v in HEADERS.items() if k != "Cache-Control"}


def test_a_schedule_without_authorization_never_contacts_ea(monkeypatch, capsys):
    config = json.loads((ROOT / "deploy/collector/vercel.json").read_text(encoding="utf-8"))
    schedule, between = config["schedules"].values()
    # One cron line cannot say "every 90 minutes", so two take turns and do the same work.
    assert (schedule.pop("schedule"), between.pop("schedule")) == ("0 */3 * * *", "30 1-22/3 * * *")
    assert schedule == between
    *shell, script = schedule["run"]
    # `&&` stops at the first refusal, so nothing runs after an unauthorized collection.
    collect, classify = (step.split() for step in script.split(" && "))
    assert shell == ["sh", "-c"] and classify == ["club-metrics", "classify"]
    program, *arguments = collect
    assert program == "club-metrics"
    settings = Settings(_env_file=None, database_url="postgresql://x@db.test/x", ea_club_id="1")
    monkeypatch.setattr(cli, "Settings", lambda: settings)
    monkeypatch.setattr(cli, "EAClient", lambda *_a, **_kw: pytest.fail("contacted EA"))
    assert cli.main(arguments) == 3
    assert "not authorized" in capsys.readouterr().err


# --- Database logins ---------------------------------------------------------------------


@contextmanager
def login(owner, name):
    """A disposable copy of the role that scripts/<name>_role.sql creates."""
    role, password = f"{name}_{uuid4().hex[:8]}", f"Aa1-{token_hex(16)}"
    script = (ROOT / f"scripts/{name}_role.sql").read_text(encoding="utf-8")
    engine = make_engine(plain_url(owner.url.set(username=role, password=password)))
    try:
        with owner.begin() as connection:
            connection.exec_driver_sql(script.replace(f"clubmetrics_{name}", role))
            connection.exec_driver_sql(f"alter role {role} password '{password}'")
        yield engine
    finally:
        engine.dispose()
        drop_role(owner, role)


@pytest.fixture
def owner(databases):
    engine = databases()
    config = Config(ROOT / "alembic.ini")
    config.attributes["engine"] = engine
    command.upgrade(config, "head")
    return engine


def test_an_unrestricted_database_login_serves_nothing(hosted, owner):
    client = hosted(owner, check=require_reader)
    sign_in(client, OWNER_KEY)
    for _ in range(2):  # A failed check is not remembered as passed.
        response = client.get("/api/overview")
        assert response.status_code == 503
        assert response.json() == {"detail": "the application is not configured safely"}


def test_synthetic_data_goes_in_through_one_login_and_out_through_another(hosted, owner):
    script = load("synthetic_archive")
    now = datetime(2026, 12, 28, 12, tzinfo=UTC)
    with login(owner, "collector") as collector, login(owner, "reader") as reader:
        settings = Settings(
            _env_file=None,
            database_url=plain_url(collector.url),
            ea_club_id=CLUB_ID,
            ea_game_edition=SYNTHETIC,
        )
        assert script.fill(settings, now)["conclusions"] > 0
        with pytest.raises(SystemExit, match="refused"):  # Never on top of another archive.
            script.fill(settings, now)
        for statement in ("delete from matches", "drop table matches", "create table x (id int)"):
            with pytest.raises(DBAPIError), collector.begin() as connection:
                connection.execute(text(statement))
        with pytest.raises(PermissionError):
            require_reader(collector)

        client = hosted(reader, clock=lambda: now, check=require_reader)
        sign_in(client, OWNER_KEY)
        overview = client.get("/api/overview").json()
        assert sum(r["matches"] for r in overview["records"]) == script.MATCHES - 1
        assert overview["evidence"]["held"] > 0 and overview["evidence"]["states"]["inflated"] > 0
        assert not overview["coverage"]["unattended_authorized"]
        assert len(client.get("/api/players").json()) == len(script.SQUAD)

        # A synthetic deployment pointed at real records finds no club.
        with Session(owner) as session, session.begin():
            session.query(Club).update({"edition": "fc27"})
        assert client.get("/api/overview").status_code == 404
