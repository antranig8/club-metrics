"""The hosted application and its scheduler. Nobody reads anything without their own key."""

import json
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from itertools import pairwise
from secrets import token_hex
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from app import main as cli
from app.api.access import SESSION, Access, new_key, parse_people
from app.api.server import HEADERS, SHARED, create_app, require_reader
from app.config import SYNTHETIC, AppSettings, HostedSettings, Settings
from app.db.models import Base, Club, ClubSnapshot
from app.db.roles import COLLECTOR_CHANGES, require_collector
from app.db.session import make_engine
from app.ea.client import EAClient
from app.ingestion.collector import Collector, record_baseline
from app.judging.classification import classify_club
from app.judging.evidence import configured_club
from conftest import ROOT, Clock, plain_url
from factories import CLUB_ID, FakeEA, match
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


def routes(client):
    return client.app.openapi()["paths"]


@pytest.fixture
def hosted_public(engine, ea, settings):
    """A public site over one stored match of Player1 and Player2."""
    ea.responses["clubs/matches:leagueMatch"] = [match(1)]
    ea.responses["members/stats"] = {"members": [{"name": "Player1"}, {"name": "Player2"}]}
    client = EAClient("common-gen5", transport=ea.transport, sleep=lambda _: None)
    Collector(engine, client, settings).run()

    def open_app(**changes):
        config = AppSettings(
            _env_file=None,
            APP_DATABASE_URL=settings.database_url,
            ea_club_id=CLUB_ID,
            app_hold_after=NOW,
            **changes,
        )
        app = create_app(engine, config, hosts=[HOST], public=True)
        return TestClient(app, base_url=f"https://{HOST}")

    return open_app


def sign_in(client, key):
    response = client.post("/api/session", json={"key": key}, headers=SITE)
    assert response.status_code == 204, response.text
    return response


# --- Access ------------------------------------------------------------------------------


def test_every_address_with_data_needs_a_login(hosted):
    client = hosted()
    paths = [path.format(match_id="1", player_id="1") for path in client.app.openapi()["paths"]]
    assert len(paths) == 9
    for path in paths:
        response = client.get(path)
        if path == "/api/session":
            assert response.json() == {
                "login": True, "name": None, "role": None, "individuals": False,
                "synthetic": True,
            }  # fmt: skip
        else:
            assert (response.status_code, response.json()) == (401, {"detail": "sign in first"})


def test_a_member_sees_the_club_and_only_an_owner_sees_individuals(hosted):
    client = hosted()
    sign_in(client, MEMBER_KEY)
    session = client.get("/api/session").json()
    assert (session["role"], session["individuals"]) == ("member", False)
    assert client.get("/api/statistics").status_code == 200
    for path in (
        "/api/players",
        "/api/roster",
        "/api/squad",
        "/api/players/501",
        "/api/matches/9000001",
    ):
        assert client.get(path).status_code == 403
    sign_in(client, OWNER_KEY)
    assert client.get("/api/session").json()["individuals"] is True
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


def test_every_answer_carries_the_headers(hosted, monkeypatch, caplog):
    client = hosted()
    sign_in(client, OWNER_KEY)

    def fail(*_):
        raise RuntimeError("a private row")

    monkeypatch.setattr("app.api.server.catalogue", fail)
    evil = {"Host": "evil.test"}
    answers = {
        400: client.get("/api/session", headers=evil),
        401: hosted().get("/api/overview"),
        403: client.get("/api/session", headers={"Origin": "https://evil.test"}),
        404: client.get("/api/nothing"),
        405: client.put("/api/session", headers=SITE),
        422: client.get("/api/matches?limit=0"),
        500: client.get("/api/statistics"),
        503: client.get("/api/players"),
        200: client.get("/api/session"),
    }
    for status, response in answers.items():
        assert response.status_code == status
        assert {name: response.headers.get(name) for name in HEADERS} == HEADERS, status
    assert answers[500].json() == {"detail": "something went wrong"}
    assert "RuntimeError" in caplog.text and "a private row" not in caplog.text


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
        assert answer.json()["role"] == {"vercel": "owner", "public": "visitor"}[login]
        assert answer.json()["individuals"] is True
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


def test_answers_that_name_people_are_never_kept(hosted_public):
    client = hosted_public()
    for path in ("/api/overview", "/api/matches", "/api/statistics", "/api/session"):
        assert client.get(path).headers["cache-control"] == SHARED, path
    people = (
        "/api/players",
        "/api/players/501",
        "/api/matches/9000001",
        "/api/roster",
        "/api/squad",
    )
    for path in people:
        response = client.get(path)
        assert (response.status_code, response.headers["cache-control"]) == (200, "no-store")
    # Every route is one or the other. One that is added later is not kept unless it says so.
    covered = {path.format(player_id="501", match_id="9000001") for path in routes(client)}
    assert covered == {*people, "/api/overview", "/api/matches", "/api/statistics", "/api/session"}
    # What may be kept names nobody.
    kept = client.get("/api/overview").text + client.get("/api/matches").text
    assert "Player1" not in kept and '"501"' not in kept


def test_a_withdrawal_reaches_every_public_answer_at_once(hosted_public):
    before, after = hosted_public(), hosted_public(app_hidden_players="player1")
    assert before.get("/api/players/501").status_code == 200
    for path in routes(after):
        page = after.get(path.format(player_id="501", match_id="9000001"))
        assert "Player1" not in page.text and '"501"' not in page.text
    assert after.get("/api/players/501").status_code == 404


def test_a_public_site_must_say_who_withdrew_and_who_was_told(environment):
    real = {
        "APP_LOGIN": "public",
        "APP_PEOPLE": None,
        "APP_SESSION_SECRET": None,
        "EA_GAME_EDITION": "fc27",
        "APP_PRIVATE_APPROVED": "2026-12-27",
    }
    told = {"APP_INFORMED_AT": "2026-12-27T12:00:00Z"}
    for blank in (None, "", "  ", ",", " , ", ",,\u3000,", "none,"):
        with pytest.raises(ValidationError, match="APP_HIDDEN_PLAYERS, or the word none"):
            environment(**real, **told, APP_HIDDEN_PLAYERS=blank)
    for wrong in ("501 502", "501;502", "501\uff0c502", '""', '"501"', "\u200b", "-"):
        with pytest.raises(ValidationError, match=r"commas|without quotes"):
            environment(**real, **told, APP_HIDDEN_PLAYERS=wrong)
    with pytest.raises(ValidationError, match="APP_INFORMED_AT"):
        environment(**real, APP_HIDDEN_PLAYERS="none", APP_INFORMED_AT=None)
    for entered, people in (
        ("none", []),
        (" None ", []),
        ("501", ["501"]),
        ("501, Some Name,", ["501", "Some Name"]),
        ("none, 501", ["none", "501"]),
    ):
        assert environment(**real, **told, APP_HIDDEN_PLAYERS=entered).withdrawn == people
    # Nobody but the owner looks at the others, and invented people need no notice.
    environment(**real | {"APP_LOGIN": "vercel"}, APP_HIDDEN_PLAYERS=None, APP_INFORMED_AT=None)
    environment(**real | {"EA_GAME_EDITION": SYNTHETIC})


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
    # Midnight included, consecutive runs are 90 minutes apart.
    starts = sorted([h * 60 for h in range(0, 24, 3)] + [h * 60 + 30 for h in range(1, 23, 3)])
    assert {b - a for a, b in pairwise([*starts, 24 * 60])} == {90}
    program, *arguments = schedule["run"]
    assert program == "club-metrics"
    assert arguments == ["collect", "--unattended", "--classify"]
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
        assert len(client.get("/api/players").json()) == len(script.SQUAD)

        # A synthetic deployment pointed at real records finds no club.
        with Session(owner) as session, session.begin():
            session.query(Club).update({"edition": "fc27"})
        assert client.get("/api/overview").status_code == 404


def test_the_collector_login_can_do_its_whole_job_and_no_more(owner):
    """First import, correction, rename, rejection, replay and classification."""
    league = "clubs/matches:leagueMatch"
    ea, clock = FakeEA(), Clock()
    with login(owner, "collector") as collector:
        require_collector(collector)
        settings = Settings(
            _env_file=None, database_url=plain_url(collector.url), ea_club_id=CLUB_ID
        )

        def collect():
            clock.advance(5400)
            client = EAClient("common-gen5", transport=ea.transport, sleep=lambda _: None)
            result = Collector(collector, client, settings, clock=clock).run(force_aggregates=True)
            classify_club(collector, configured_club(collector, settings), clock.now)
            return result

        broken = match(3)
        saved = broken.pop("timestamp")
        ea.responses[league] = [broken, match(2), match(1)]
        first = collect()
        assert (first.matches_inserted, first.matches_rejected) == (2, 1)
        ea.responses[league] = [broken | {"timestamp": saved}, match(2, goals=(7, 1)), match(1)]
        ea.responses[league][2]["players"][CLUB_ID]["501"]["playername"] = "Renamed"
        second = collect()
        assert second.matches_inserted == 1 and second.matches_updated == 2
        assert collect().matches_updated == 0

        with owner.connect() as connection:
            count = {
                table: connection.scalar(text(f"select count(*) from {table}"))
                for table in ("match_revisions", "match_classifications", "club_snapshots")
            }
        assert count["match_revisions"] == 2 and all(count.values())

        for statement in (
            "delete from matches",
            "truncate match_revisions",
            "update match_revisions set raw = '{}'",
            "update match_classifications set value = null",
            "update matches set api_match_type = 'friendlyMatch'",
            "update club_snapshots set raw = '{}'",
            "update club_snapshots set source_endpoint = 'x'",
            "update player_stat_snapshots set observed_at = now()",
            "select * from opponent_snapshots",
            "alter table club_snapshots disable trigger all",
        ):
            with (
                pytest.raises(DBAPIError, match=r"permission denied|must be owner"),
                collector.begin() as connection,
            ):
                connection.exec_driver_sql(statement)


def test_only_the_owner_can_write_manual_evidence(owner, monkeypatch, tmp_path, capsys):
    now = datetime(2026, 12, 28, 12, tzinfo=UTC)
    seen = {"season": 1}
    with login(owner, "collector") as collector:
        settings = Settings(
            _env_file=None, database_url=plain_url(collector.url), ea_club_id=CLUB_ID
        )
        client = EAClient("common-gen5", transport=FakeEA().transport, sleep=lambda _: None)
        Collector(collector, client, settings).run()
        with pytest.raises(DBAPIError, match="manual evidence belongs"):
            record_baseline(collector, settings, seen, now)
        monkeypatch.setattr(cli, "Settings", lambda: settings)
        file = tmp_path / "seen.json"
        file.write_text("{}")
        monkeypatch.setattr(cli, "check_observation", lambda *_: type("O", (), {"screens": None}))
        assert cli.main(["baseline", str(file)]) == 1
        assert "only the database owner's login" in capsys.readouterr().err

        assert record_baseline(owner, settings, seen, now)
        # Even the one column a collector may change is closed on these rows.
        with (
            pytest.raises(DBAPIError, match="manual evidence belongs"),
            collector.begin() as connection,
        ):
            connection.exec_driver_sql("update club_snapshots set last_observed_at = now()")
        # Were relabeling ever granted by mistake, the evidence would still be safe.
        with owner.begin() as connection:
            connection.exec_driver_sql(
                f"grant update on club_snapshots to {collector.url.username}"
            )
        for change in ("source_endpoint = 'x'", "raw = '{}'", "source_endpoint = 'manual:x'"):
            with (
                pytest.raises(DBAPIError, match="manual evidence belongs"),
                collector.begin() as connection,
            ):
                connection.exec_driver_sql(f"update club_snapshots set {change}")
        with Session(owner) as session:
            manual = session.query(ClubSnapshot).filter_by(source_endpoint="manual:in_game").one()
            assert manual.raw == seen


def test_a_collector_login_with_other_grants_is_refused(owner):
    assert set(COLLECTOR_CHANGES) == set(Base.metadata.tables) - {"opponent_snapshots"}
    with pytest.raises(PermissionError):
        require_collector(owner)
    with login(owner, "reader") as reader, pytest.raises(PermissionError):
        require_collector(reader)
    with login(owner, "collector") as collector:
        role = collector.url.username

        def rejects(*statements):
            for statement in statements:
                with owner.begin() as connection:
                    connection.exec_driver_sql(statement)
                with pytest.raises(PermissionError):
                    require_collector(collector)
                with owner.begin() as connection:  # Repeating the script repairs the grants.
                    script = (ROOT / "scripts/collector_role.sql").read_text(encoding="utf-8")
                    connection.exec_driver_sql(script.replace("clubmetrics_collector", role))
                require_collector(collector)

        rejects(
            f"grant select, insert, update on all tables in schema public to {role}",
            f"grant delete on matches to {role}",
            f"grant update (raw) on match_revisions to {role}",
            f"grant select on opponent_snapshots to {role}",
            f"revoke insert on match_classifications from {role}",
            f"revoke update (raw) on matches from {role}",
            f"revoke usage on matches_id_seq from {role}",
        )
        for state in ("disable", "enable"):
            with owner.begin() as connection:
                connection.exec_driver_sql(
                    f"alter table club_snapshots {state} trigger protect_manual_evidence"
                )
            if state == "disable":
                with pytest.raises(PermissionError):
                    require_collector(collector)
        require_collector(collector)


def test_a_scheduled_run_checks_its_login_before_asking_ea(owner, monkeypatch, capsys):
    settings = Settings(
        _env_file=None,
        database_url=plain_url(owner.url),
        ea_club_id=CLUB_ID,
        unattended_until=datetime.now(UTC) + timedelta(days=1),
        unattended_club=f"fc27/common-gen5/{CLUB_ID}",
    )
    monkeypatch.setattr(cli, "Settings", lambda: settings)
    monkeypatch.setattr(cli, "EAClient", lambda *_a, **_kw: pytest.fail("contacted EA"))
    assert cli.main(["collect", "--unattended"]) == 1
    assert "collector_role.sql" in capsys.readouterr().err
    with owner.connect() as connection:
        assert connection.scalar(text("select count(*) from ingestion_runs")) == 0
