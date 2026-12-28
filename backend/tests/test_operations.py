"""Scheduled operation: every run starts without memory, may be cut off, repeated or missed."""

import time
from datetime import UTC, datetime, timedelta
from random import Random

import httpx
import pytest
from app import main as cli
from app.config import Settings
from app.db.models import IngestionRun, Match
from app.db.session import advisory_lock
from app.ea.client import MATCH_TYPES, EABudgetError, EAClient
from app.ingestion import continuity
from app.ingestion.collector import Collector
from app.ingestion.continuity import Shortfall, interruptions, league_shortfalls
from app.ingestion.status import collection_status, overdue_after
from app.ingestion.worker import unattended_cycle
from app.judging.classification import classify_club
from app.judging.evidence import configured_club
from factories import BASE_TIME, CLUB_ID, match
from sqlalchemy import select, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

LEAGUE = "clubs/matches:leagueMatch"
SEASON = "currentSeasonLeaderboard/search"
START = datetime(2027, 1, 1, tzinfo=UTC)


def hours(*values):
    return [START + timedelta(hours=value) for value in values]


def runs(engine):
    with Session(engine) as session:
        return session.scalars(select(IngestionRun).order_by(IngestionRun.id)).all()


def classify(engine, settings, clock):
    classify_club(engine, configured_club(engine, settings), clock.now)


def authorized(settings, until):
    return settings.model_copy(
        update={"unattended_until": until, "unattended_club": settings.club_key}
    )


def fresh_process(engine, ea, settings, clock, **options):
    if settings.unattended_until is None:
        settings = authorized(settings, clock.now + timedelta(days=1))
    client = EAClient("common-gen5", transport=ea.transport, sleep=lambda _: None, **options)
    return Collector(engine, client, settings, clock=clock)


# --- Refusals ----------------------------------------------------------------------------


def test_a_refusal_holds_back_later_processes(engine, ea, settings, clock):
    ea.responses["clubs/info"] = httpx.Response(403)
    waits = []
    for _ in range(3):
        assert fresh_process(engine, ea, settings, clock).run().blocked
        waits.append((runs(engine)[-1].retry_at - clock.now).total_seconds())
        ea.requests.clear()
        clock.advance(waits[-1] - 1)
        assert fresh_process(engine, ea, settings, clock).run().status == "deferred"
        assert ea.requests == []
        clock.advance(1)
    assert waits == [600, 1200, 2400]
    assert len(runs(engine)) == 3  # Waiting is not a run.

    ea.responses["clubs/info"] = {settings.ea_club_id: {"name": "Example FC"}}
    assert fresh_process(engine, ea, settings, clock).run().status == "success"
    assert runs(engine)[-1].retry_at is None


def test_the_wait_ea_asks_for_survives_the_process(engine, ea, settings, clock):
    ea.responses[LEAGUE] = httpx.Response(429, headers={"Retry-After": "7200"})
    fresh_process(engine, ea, settings, clock).run()
    assert runs(engine)[-1].retry_at == clock.now + timedelta(seconds=7200)
    report = collection_status(engine, settings, clock.now)
    assert {"no_recent_sync", "refused_by_ea"} <= set(report["attention"])


# --- Repeated, overlapping and frozen runs -----------------------------------------------


def test_a_repeated_delivery_does_not_call_ea_again(engine, ea, settings, clock):
    assert fresh_process(engine, ea, settings, clock).run(unattended=True).status == "success"
    ea.requests.clear()
    clock.advance(60)
    assert fresh_process(engine, ea, settings, clock).run(unattended=True).status == "skipped"
    assert ea.requests == []
    # A person may repeat at will, and the next scheduled run is unaffected.
    assert fresh_process(engine, ea, settings, clock).run().status == "success"
    clock.advance(300)
    assert fresh_process(engine, ea, settings, clock).run(unattended=True).status == "success"


@pytest.mark.parametrize("interval", [3600, 5400])
def test_a_late_repeat_belongs_to_the_same_slot(engine, ea, settings, clock, interval):
    settings = settings.model_copy(update={"poll_interval_seconds": interval})
    start = clock.now

    def deliver(seconds):
        clock.now = start + timedelta(seconds=seconds)
        ea.requests.clear()
        return fresh_process(engine, ea, settings, clock).run(unattended=True).status

    assert deliver(0) == "success"
    for seconds in (299, 300, 900):
        assert deliver(seconds) == "skipped" and ea.requests == []
    # The next slot counts even if this one started 15 minutes late and that one on time.
    assert deliver(interval - 900) == "success"
    assert len(runs(engine)) == 2


def test_a_repeat_may_recover_what_an_unsuccessful_run_missed(engine, ea, settings, clock):
    settings = settings.model_copy(update={"poll_interval_seconds": 5400})
    ea.responses[LEAGUE] = httpx.Response(503)
    assert fresh_process(engine, ea, settings, clock).run(unattended=True).status == "partial"
    clock.advance(299)
    assert fresh_process(engine, ea, settings, clock).run(unattended=True).status == "skipped"
    ea.responses[LEAGUE] = [match(1)]
    clock.advance(1)
    assert fresh_process(engine, ea, settings, clock).run(unattended=True).status == "success"


def test_a_killed_run_can_be_repeated_at_once(engine, ea, settings, clock, monkeypatch):
    killed = fresh_process(engine, ea, settings, clock)

    def kill(*_):
        raise KeyboardInterrupt

    monkeypatch.setattr(killed, "_collect", kill)
    with pytest.raises(KeyboardInterrupt):
        killed.run(unattended=True)
    assert [run.status for run in runs(engine)] == ["running"]
    assert fresh_process(engine, ea, settings, clock).run(unattended=True).status == "success"
    assert [run.status for run in runs(engine)] == ["interrupted", "success"]


def test_a_frozen_run_loses_the_lock(engine):
    with advisory_lock(engine, "frozen", 1) as first:
        assert first
        with advisory_lock(engine, "frozen", 1) as second:
            assert not second
        time.sleep(1.5)
        with advisory_lock(engine, "frozen", 60) as third:
            assert third
    # Leaving the block after losing the lock raises nothing, and the pool stays usable.
    with advisory_lock(engine, "frozen", 60) as again:
        assert again


def test_the_lease_does_not_follow_the_connection_back_to_the_pool(engine):
    with advisory_lock(engine, "lease", 1):
        pass
    with engine.connect() as connection:
        assert connection.exec_driver_sql("show idle_session_timeout").scalar() == "0"


# --- Time budget -------------------------------------------------------------------------


def test_a_slow_ea_ends_the_cycle_in_time_and_loses_nothing(engine, ea, settings, clock):
    now = [0.0]

    def slow(response):
        def answer(_request):
            now[0] += 100
            return response

        return answer

    ea.responses["clubs/overallStats"] = slow(httpx.Response(503))
    ea.responses[SEASON] = slow(httpx.Response(503))
    result = fresh_process(engine, ea, settings, clock, monotonic=lambda: now[0]).run()
    assert result.out_of_time and not result.blocked and not result.matches_synced
    assert result.endpoint_results[LEAGUE]["status"] == "skipped"
    assert now[0] <= settings.cycle_budget_seconds + 100
    [run] = runs(engine)
    assert (run.status, run.retry_at, run.finished_at) == ("partial", None, clock.now)

    ea.responses["clubs/overallStats"] = [{"clubId": settings.ea_club_id, "wins": "1"}]
    ea.responses[SEASON] = []
    assert fresh_process(engine, ea, settings, clock).run().matches_inserted == 2


def test_no_retry_is_started_that_cannot_finish(ea):
    slept = []
    client = EAClient(
        "common-gen5", transport=ea.transport, sleep=slept.append, monotonic=lambda: 0.0
    )
    ea.responses["clubs/info"] = httpx.Response(429, headers={"Retry-After": "20"})
    client.start_budget(10)
    with pytest.raises(EABudgetError) as raised:
        client.club_info("1001")
    assert (slept, raised.value.retry_after, len(ea.requests)) == ([], 20, 1)


def test_running_out_of_time_still_honors_a_requested_wait(engine, ea, settings, clock):
    settings = settings.model_copy(update={"cycle_budget_seconds": 10})
    ea.responses["clubs/overallStats"] = httpx.Response(503, headers={"Retry-After": "20"})
    result = fresh_process(engine, ea, settings, clock, monotonic=lambda: 0.0).run()
    assert result.out_of_time and result.blocked
    assert runs(engine)[-1].retry_at >= clock.now + timedelta(seconds=20)


# --- Authorization and heartbeat ---------------------------------------------------------


@pytest.mark.parametrize("command", [["worker"], ["collect", "--unattended"]])
@pytest.mark.parametrize("until", [None, "2026-01-01T00:00:00Z"])
def test_unattended_collection_needs_a_current_authorization(monkeypatch, capsys, command, until):
    monkeypatch.setattr(cli, "make_engine", lambda _: None)
    monkeypatch.setattr(cli, "EAClient", lambda *_a, **_kw: pytest.fail("contacted EA"))
    settings = Settings(
        _env_file=None, database_url="postgresql://u@h/d", ea_club_id="1", unattended_until=until
    )
    monkeypatch.setattr(cli, "Settings", lambda: settings)
    assert cli.main(command) == 3
    assert "not authorized" in capsys.readouterr().err


def test_authorization_ends_by_itself():
    settings = Settings(
        _env_file=None,
        database_url="postgresql://u@h/d",
        ea_club_id="1",
        unattended_until="2027-01-31T00:00:00Z",
        unattended_club="fc27/common-gen5/1",
    )
    assert settings.allows_unattended(datetime(2027, 1, 30, tzinfo=UTC))
    assert settings.allows_unattended(datetime(2027, 1, 30, 23, 59, 59, tzinfo=UTC))
    assert not settings.allows_unattended(datetime(2027, 1, 31, tzinfo=UTC))
    # The approval names one club in one edition on one platform.
    now = datetime(2027, 1, 1, tzinfo=UTC)
    for other in ({"ea_club_id": "2"}, {"ea_platform": "x"}, {"ea_game_edition": "fc28"}):
        assert not settings.model_copy(update=other).allows_unattended(now)
    assert not settings.model_copy(update={"unattended_club": ""}).allows_unattended(now)
    with pytest.raises(ValueError):  # Without an offset, the end would be ambiguous.
        Settings(
            _env_file=None,
            database_url="postgresql://u@h/d",
            ea_club_id="1",
            unattended_until="2027-01-31T00:00:00",
        )


def test_heartbeat_is_sent_only_after_a_sync(engine, ea, settings, clock, caplog):
    beats = []

    def monitor(request):
        beats.append((str(request.url), request.content))
        return httpx.Response(200 if len(beats) == 1 else 500)

    def cycle():
        return unattended_cycle(
            fresh_process(engine, ea, settings, clock),
            "https://monitor.test/secret",
            transport=httpx.MockTransport(monitor),
        )

    assert cycle().matches_synced
    assert beats == [("https://monitor.test/secret", b"")]
    clock.advance(600)
    ea.responses[LEAGUE] = httpx.Response(503)
    assert not cycle().matches_synced
    assert len(beats) == 1

    clock.advance(600)
    ea.responses[LEAGUE] = [match(1)]
    assert cycle().matches_synced  # A failing monitor never fails the collection.
    assert "heartbeat failed" in caplog.text and "secret" not in caplog.text


def test_a_finished_job_is_reported_apart_from_a_sync(engine, ea, settings, clock, caplog):
    beats, steps = [], []

    def cycle(fail=False):
        def follow_up():
            steps.append(clock.now)
            if fail:
                raise RuntimeError("a private row")

        beats.clear()
        clock.advance(600)
        return unattended_cycle(
            fresh_process(engine, ea, settings, clock),
            "https://monitor.test/sync",
            follow_up=follow_up,
            job_heartbeat_url="https://monitor.test/job",
            transport=httpx.MockTransport(
                lambda request: beats.append(request.url.path) or httpx.Response(200)
            ),
        )

    assert cycle().status == "success" and beats == ["/sync", "/job"]
    # Matches arrived although the member list did not. They are still classified.
    ea.responses["members/stats"] = httpx.Response(503)
    clock.advance(3600)
    result = cycle()
    assert (result.status, result.matches_synced, beats) == ("partial", True, ["/sync"])
    assert len(steps) == 2
    assert "incomplete_run" in collection_status(engine, settings, clock.now)["attention"]
    ea.responses["members/stats"] = {"members": [{"name": "Player1"}]}
    result = cycle(fail=True)
    assert (result.status, result.follow_up_failed, beats) == ("success", True, ["/sync"])
    assert "private row" not in caplog.text
    # A repeat, or a run that EA's pause holds back, finishes nothing.
    steps.clear()
    clock.advance(-600)
    assert cycle().status == "skipped" and (beats, steps) == ([], [])


@pytest.mark.parametrize(
    "url",
    [
        "postgresql://u:pw@ep-x-123-pooler.eu-central-1.aws.neon.tech/d",
        "postgresql://u:pw@aws-0-eu.pooler.supabase.com:6543/d",
        "postgresql://u:pw@h:notaport/d",
        "postgresql://u:pw@h/d?host=other",
        "postgresql://u:pw@EP-X-POOLER.eu.neon.tech/d",
    ],
)
def test_transaction_poolers_are_refused_without_leaking_the_password(url):
    with pytest.raises(ValueError) as raised:
        Settings(_env_file=None, database_url=url, ea_club_id="1")
    assert "pw" not in str(raised.value)


@pytest.mark.parametrize(
    "url",
    [
        "postgresql://u@ep-x-123.eu-central-1.aws.neon.tech/d?sslmode=require",
        "postgresql://u@aws-0-eu.pooler.supabase.com:5432/d",
    ],
)
def test_direct_and_session_connections_are_accepted(url):
    Settings(_env_file=None, database_url=url, ea_club_id="1")


# --- Missing matches ---------------------------------------------------------------------


def test_a_growing_excess_locates_missing_league_matches():
    played = hours(0, 1, 2, 30, 31)
    readings = list(zip(hours(5, 40), [43, 47], strict=True))  # 40 before collection, then 2 lost.
    assert league_shortfalls(played, readings) == [Shortfall(*hours(5, 40), missing=2)]
    assert league_shortfalls(played, list(zip(hours(5, 40), [43, 45], strict=True))) == []


@pytest.mark.parametrize(
    ("times", "games", "why"),
    [
        ((5, 31.5, 40), (43, 46, 45), "a reading soon after a match is not judged"),
        ((5, 35, 40), (43, 44, 45), "a counter that lags and recovers is not a loss"),
        ((5, 40, 41), (43, 2, 2), "a new season restarts the counter"),
        ((), (), "nothing to compare"),
    ],
)
def test_counter_noise_is_not_reported_as_missing(times, games, why):
    readings = list(zip(hours(*times), games, strict=True))
    if "season" in why:
        assert league_shortfalls(hours(0, 1, 2, 30, 31), readings) == []
    elif "soon" in why:
        assert league_shortfalls(hours(0, 1, 2, 30, 31), readings[:2]) == []
    else:
        assert league_shortfalls(hours(0, 1, 2, 30, 31), readings) == []


def test_interruptions_include_the_present():
    limit = timedelta(hours=2)
    assert interruptions(hours(0, 1, 5), START + timedelta(hours=8), limit) == [
        tuple(hours(1, 5)),
        tuple(hours(5, 8)),
    ]
    assert interruptions([], START, limit) == []


def test_status_reports_losses_that_the_window_cannot_show(engine, ea, settings, clock):
    """Three matches were played and two were stored. The windows overlap, so only EA's
    season counter reveals the loss."""
    clock.now = datetime.fromtimestamp(BASE_TIME, UTC) + timedelta(hours=8)
    fresh_process(engine, ea, settings, clock).run()
    clock.advance(6 * 3600)
    ea.responses[LEAGUE] = [match(n) for n in (12, 10, 2, 1)]
    ea.responses[SEASON][1].update(gamesPlayed="43", wins="23")
    fresh_process(engine, ea, settings, clock).run()
    classify(engine, settings, clock)

    report = collection_status(engine, settings, clock.now)
    assert report["healthy"] and report["suspected_gaps"] == []
    [loss] = report["league_matches_counted_by_ea_but_not_stored"]
    assert loss["missing"] == 1
    assert len(report["interruptions_last_30_days"]) == 1
    assert report["attention"] == ["new_league_shortfall"]
    # An old loss stays in the report and stops raising alerts.
    clock.advance(continuity.SETTLING_TIME.total_seconds() + 8 * 86400)
    later = collection_status(engine, settings, clock.now)
    assert later["league_matches_counted_by_ea_but_not_stored"] == [loss]
    assert "new_league_shortfall" not in later["attention"]


def test_status_shows_how_close_the_window_came_to_losing_matches(engine, ea, settings, clock):
    fresh_process(engine, ea, settings, clock).run()
    for newest in (10, 19):
        clock.advance(600)
        ea.responses[LEAGUE] = [match(n) for n in range(newest, newest - 10, -1)]
        fresh_process(engine, ea, settings, clock).run()
    report = collection_status(engine, settings, clock.now)
    assert report["smallest_window_overlap_last_30_days"]["leagueMatch"] == 1
    with Session(engine) as session:
        assert len(session.scalars(select(Match)).all()) == 19


def test_the_first_missed_run_is_overdue_and_an_ordinary_late_one_is_not():
    minutes = {s // 60: overdue_after(s).total_seconds() / 60 for s in (300, 1800, 3600, 5400)}
    assert minutes == {5: 15, 30: 55, 60: 85, 90: 115}
    for interval, limit in minutes.items():
        assert interval < 30 or interval + 15 + 5 < limit < 2 * interval


def test_a_shrinking_overlap_raises_an_alert_before_anything_is_lost(engine, ea, settings, clock):
    fresh_process(engine, ea, settings, clock).run()

    def attention(newest):
        clock.advance(600)
        ea.responses[LEAGUE] = [match(n) for n in range(newest, newest - 10, -1)]
        fresh_process(engine, ea, settings, clock).run()
        return collection_status(engine, settings, clock.now)["attention"]

    assert "low_window_overlap" in attention(9)  # Two of ten were known.
    clock.advance(86400)
    assert "low_window_overlap" not in attention(15)  # Four were known.
    assert "low_window_overlap" in attention(22)


def test_refusals_in_a_row_need_a_decision(engine, ea, settings, clock):
    ea.responses["clubs/info"] = httpx.Response(403)
    for number in range(1, 4):
        fresh_process(engine, ea, settings, clock).run()
        attention = collection_status(engine, settings, clock.now)["attention"]
        assert ("repeatedly_refused_by_ea" in attention) == (number == 3)
        clock.now = runs(engine)[-1].retry_at


def test_matches_left_without_a_conclusion_are_noticed(engine, ea, settings, clock):
    def waiting():
        report = collection_status(engine, settings, clock.now)
        assert ("classification_behind" in report["attention"]) == bool(
            report["matches_awaiting_classification"]
        )
        return report["matches_awaiting_classification"]

    fresh_process(engine, ea, settings, clock).run()
    assert waiting() == 0  # The step after collection may still be running.
    clock.advance(3600)
    assert waiting() == 2
    classify(engine, settings, clock)
    assert waiting() == 0


@pytest.mark.parametrize("interval", [300, 5400])
def test_a_correction_that_was_not_classified_again_is_noticed(
    engine, ea, settings, clock, interval
):
    """The heartbeats differ: matches arrived, the whole job failed. Status says so as well."""
    settings = settings.model_copy(update={"poll_interval_seconds": interval})
    beats = []

    def cycle(follow_up):
        beats.clear()
        clock.advance(5400)
        return unattended_cycle(
            fresh_process(engine, ea, settings, clock),
            "https://monitor.test/sync",
            follow_up=follow_up,
            job_heartbeat_url="https://monitor.test/job",
            transport=httpx.MockTransport(
                lambda request: beats.append(request.url.path) or httpx.Response(200)
            ),
        )

    def fail():
        raise RuntimeError

    def waiting():
        report = collection_status(engine, settings, clock.now)
        count = report["matches_awaiting_classification"]
        assert ("classification_behind" in report["attention"]) == bool(count)
        return count

    cycle(lambda: classify(engine, settings, clock))
    clock.advance(3600)
    assert (waiting(), beats) == (0, ["/sync", "/job"])
    corrected = match(2)
    corrected["clubs"][CLUB_ID]["matchType"] = "5"
    ea.responses[LEAGUE] = [corrected, match(1)]
    result = cycle(fail)
    assert (result.matches_updated, result.follow_up_failed, beats) == (1, True, ["/sync"])
    assert waiting() == 0  # The step after collection may still be running.
    clock.advance(600)
    assert waiting() >= 1
    # Collecting again without anything new does not hide it. Classifying resolves it.
    cycle(fail)
    assert waiting() >= 1
    cycle(lambda: classify(engine, settings, clock))
    assert (waiting(), beats) == (0, ["/sync", "/job"])


def test_the_end_of_an_authorization_is_announced(engine, settings, clock):
    settings = authorized(settings, clock.now + timedelta(days=3))
    soon = "authorization_ends_soon"
    assert soon not in collection_status(engine, settings, clock.now)["attention"]
    clock.advance(86400)
    assert soon in collection_status(engine, settings, clock.now)["attention"]
    clock.advance(2 * 86400)
    assert soon not in collection_status(engine, settings, clock.now)["attention"]


def test_strict_status_fails_on_anything_that_needs_attention(monkeypatch, capsys):
    settings = Settings(_env_file=None, database_url="postgresql://u@h/d", ea_club_id="1")
    monkeypatch.setattr(cli, "Settings", lambda: settings)
    monkeypatch.setattr(cli, "make_engine", lambda _: None)
    report = {"healthy": True, "attention": ["rejected_matches"]}
    monkeypatch.setattr(cli, "collection_status", lambda *_: report)
    assert (cli.main(["status"]), cli.main(["status", "--strict"])) == (0, 1)


# --- Rehearsal ---------------------------------------------------------------------------


# --- Every 90 minutes ----------------------------------------------------------------------


@pytest.fixture
def every_90(settings):
    return settings.model_copy(
        update={"poll_interval_seconds": 5400, "aggregate_interval_seconds": 2400}
    )


def newest_ten(count, minutes=18):
    """EA's window after `count` matches in a row, `minutes` apart."""
    return [
        match(n) | {"timestamp": BASE_TIME + n * minutes * 60}
        for n in range(count, max(count - 10, 0), -1)
    ]


@pytest.mark.parametrize("match_type", MATCH_TYPES)
def test_a_missed_slot_is_noticed_before_the_next_run_could_lose_matches(
    engine, ea, every_90, clock, match_type
):
    """One run on time, one missed and one 15 minutes late, 195 minutes apart, while matches
    finish every 18 minutes. Every category has a window of its own."""
    window = f"clubs/matches:{match_type}"
    ea.responses[LEAGUE] = []
    ea.responses[window] = newest_ten(10)
    clock.now = datetime.fromtimestamp(BASE_TIME, UTC) + timedelta(minutes=185)

    def attention(minutes=0):
        report = collection_status(engine, every_90, clock.now + timedelta(minutes=minutes))
        assert report["healthy"] == ("no_recent_sync" not in report["attention"])
        return set(report["attention"])

    fresh_process(engine, ea, every_90, clock).run(unattended=True)
    assert "no_recent_sync" not in attention(110)  # An ordinary late start, still running.
    assert "no_recent_sync" in attention(116)  # Six of ten matches have been replaced.

    clock.advance(195 * 60)
    ea.responses[window] = newest_ten(18)
    fresh_process(engine, ea, every_90, clock).run(unattended=True)
    assert "low_window_overlap" in attention() and "new_window_gap" not in attention()
    report = collection_status(engine, every_90, clock.now)
    assert report["smallest_window_overlap_last_day"][match_type] == 2
    [gap] = report["interruptions_last_30_days"]
    assert gap["to"] - gap["from"] == timedelta(minutes=195)

    # With eleven new matches one is lost for good, and the category is named.
    clock.advance(195 * 60)
    ea.responses[window] = newest_ten(29)
    fresh_process(engine, ea, every_90, clock).run(unattended=True)
    assert "new_window_gap" in attention()
    report = collection_status(engine, every_90, clock.now)
    assert [g["match_type"] for g in report["suspected_gaps"]] == [match_type]
    with Session(engine) as session:
        assert len(session.scalars(select(Match)).all()) == 28


def test_a_failed_slot_is_as_overdue_as_a_missed_one(engine, ea, every_90, clock):
    fresh_process(engine, ea, every_90, clock).run(unattended=True)
    clock.advance(5400)
    ea.responses[LEAGUE] = httpx.Response(503)
    failed = fresh_process(engine, ea, every_90, clock).run(unattended=True)
    assert (failed.status, failed.matches_synced) == ("partial", False)
    attention = collection_status(engine, every_90, clock.now)["attention"]
    assert "incomplete_run" in attention and "no_recent_sync" not in attention
    clock.advance(26 * 60)
    assert "no_recent_sync" in collection_status(engine, every_90, clock.now)["attention"]


def test_a_refusal_at_this_cadence_costs_the_next_slot_and_soon_needs_a_decision(
    engine, ea, every_90, clock
):
    """The pause cannot grow, because its cap equals the interval. The alert has to."""
    ea.responses["clubs/info"] = httpx.Response(403)
    for number in range(1, 4):
        assert fresh_process(engine, ea, every_90, clock).run(unattended=True).blocked
        assert runs(engine)[-1].retry_at == clock.now + timedelta(minutes=90)
        attention = collection_status(engine, every_90, clock.now)["attention"]
        assert ("repeatedly_refused_by_ea" in attention) == (number == 3)
        ea.requests.clear()
        clock.advance(75 * 60)  # This slot started late, the next one on time.
        assert fresh_process(engine, ea, every_90, clock).run(unattended=True).status == "deferred"
        assert ea.requests == []
        clock.advance(90 * 60)
    # A longer wait is EA's to choose.
    ea.responses["clubs/info"] = httpx.Response(429, headers={"Retry-After": "20000"})
    fresh_process(engine, ea, every_90, clock).run(unattended=True)
    assert runs(engine)[-1].retry_at == clock.now + timedelta(seconds=20000)


def test_a_new_season_hides_no_later_loss(engine, ea, every_90, clock):
    clock.now = datetime.fromtimestamp(BASE_TIME, UTC) + timedelta(hours=8)

    def collect(games, *matches):
        ea.responses[LEAGUE] = [match(n) for n in matches]
        ea.responses[SEASON][1]["gamesPlayed"] = str(games)
        fresh_process(engine, ea, every_90, clock).run(unattended=True)
        report = collection_status(engine, every_90, clock.now)
        clock.advance(24 * 3600)
        return [x["missing"] for x in report["league_matches_counted_by_ea_but_not_stored"]]

    assert collect(40, 2, 1) == []
    assert collect(1, 20, 2, 1) == []  # The counter restarted.
    assert collect(3, 40, 20, 2, 1) == [1]


@pytest.mark.parametrize(("interval", "outage_hours"), [(30, 0), (30, 5), (90, 0), (90, 5)])
def test_three_unreliable_days_of_scheduled_runs(
    engine, ea, settings, clock, interval, outage_hours
):
    """Up to 15 minutes late, a tenth never started and a tenth failed by EA. Each evening has
    twelve matches in a row, more than EA's window holds. Whatever is not stored must be
    reported. Every 90 minutes one bad run can already lose something."""
    random = Random(7)
    start = datetime.fromtimestamp(BASE_TIME, UTC)
    played = {}
    for day in range(3):
        for number in range(12):
            minute = day * 1440 + 960 + number * 20
            key = 1 + day * 12 + number
            played[key] = match(key) | {"timestamp": BASE_TIME + minute * 60}
    outage = (start + timedelta(hours=40), start + timedelta(hours=40 + outage_hours))

    def finished():
        return [m for m in played.values() if m["timestamp"] + 60 <= clock.now.timestamp()]

    def window(_request):
        return httpx.Response(200, json=finished()[:-11:-1])

    def season(_request):
        entry = {"clubId": settings.ea_club_id, "gamesPlayed": str(40 + len(finished()))}
        return httpx.Response(200, json=[entry])

    ea.responses[SEASON] = season
    settings = settings.model_copy(update={"poll_interval_seconds": interval * 60})
    for slot in range(74 * 60 // interval):
        clock.now = start + timedelta(minutes=interval * slot + random.uniform(0, 15))
        if random.random() < 0.1 or outage[0] <= clock.now < outage[1]:
            continue
        ea.responses[LEAGUE] = httpx.Response(503) if random.random() < 0.1 else window
        fresh_process(engine, ea, settings, clock).run(unattended=True)

    with Session(engine) as session:
        stored = set(session.scalars(select(Match.ea_match_id)))
    missing = {m["matchId"] for m in played.values()} - stored
    report = collection_status(engine, settings, clock.now)
    reported = sum(
        loss["missing"] for loss in report["league_matches_counted_by_ea_but_not_stored"]
    )
    assert reported == len(missing)
    if interval == 30:
        assert bool(missing) == bool(outage_hours)


def test_expiry_between_requests_stops_the_cycle(engine, ea, settings, clock):
    settings = authorized(settings, clock.now + timedelta(seconds=1))

    def late(_):
        clock.advance(2)
        return httpx.Response(200, json={settings.ea_club_id: {"name": "Example"}})

    ea.responses["clubs/info"] = late
    result = fresh_process(engine, ea, settings, clock).run(unattended=True)
    assert result.status == "interrupted"
    assert ea.requests == ["clubs/info"]


def test_expired_lock_cannot_write_a_late_response(engine, ea, settings, clock, monkeypatch):
    monkeypatch.setattr("app.ingestion.collector.LEASE_MARGIN_SECONDS", 0)
    brief = settings.model_copy(update={"cycle_budget_seconds": 1})

    def frozen(_):
        time.sleep(1.5)
        ea.responses[LEAGUE] = [match(3)]
        # The replacement keeps a normal budget, since a remote database can need over a second.
        assert fresh_process(engine, ea, settings, clock).run().matches_synced
        return httpx.Response(200, json=[match(4)])

    ea.responses[LEAGUE] = frozen
    with pytest.raises(DBAPIError):
        fresh_process(engine, ea, brief, clock, monotonic=lambda: 0).run()
    assert [r.status for r in runs(engine)] == ["interrupted", "success"]
    with engine.connect() as conn:
        assert conn.execute(text("select ea_match_id from matches")).scalars().all() == ["9000003"]


def test_process_death_during_rate_limit_sleep_preserves_delay(engine, ea, settings, clock):
    def kill(_):
        raise KeyboardInterrupt

    ea.responses["clubs/info"] = httpx.Response(429, headers={"Retry-After": "25"})
    client = EAClient("common-gen5", transport=ea.transport, sleep=kill)
    with pytest.raises(KeyboardInterrupt):
        Collector(engine, client, settings, clock=clock).run()
    assert fresh_process(engine, ea, settings, clock).run().status == "deferred"
    assert ea.requests == ["clubs/info"]


def test_never_successful_snapshot_and_zero_overlap(engine, ea, settings, clock):
    ea.responses["members/stats"] = httpx.Response(500)
    collect = fresh_process(engine, ea, settings, clock)
    collect.run()
    clock.advance(4 * 3600)
    ea.responses[LEAGUE] = [match(i) for i in range(12, 2, -1)]
    collect.run()
    report = collection_status(engine, settings, clock.now)
    assert "stale_snapshots" in report["attention"]
    assert report["smallest_window_overlap_last_30_days"]["leagueMatch"] == 0


def test_reconfirming_the_counter_does_not_move_a_loss_forward(engine, ea, settings, clock):
    clock.now = datetime.fromtimestamp(BASE_TIME, UTC) + timedelta(hours=8)
    collect = fresh_process(engine, ea, settings, clock)
    collect.run()
    clock.advance(3600)
    ea.responses[SEASON][1]["gamesPlayed"] = "41"
    collect.run()
    clock.advance(8 * 86400)
    collect.run()
    report = collection_status(engine, settings, clock.now)
    assert "new_league_shortfall" not in report["attention"]
    assert report["league_matches_counted_by_ea_but_not_stored"][0]["missing"] == 1
