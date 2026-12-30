import copy
from datetime import UTC, datetime, timedelta

import httpx
import pytest
from app.config import Settings
from app.db.models import (
    Club,
    ClubMatch,
    ClubMembership,
    ClubSnapshot,
    IngestionRun,
    Match,
    MatchRevision,
    OpponentSnapshot,
    Player,
    PlayerMatchStats,
    PlayerStatSnapshot,
    RejectedMatch,
)
from app.db.session import advisory_lock
from app.ea import parsing
from app.ea.client import EAClient, EAScopeError
from app.ingestion import store
from app.ingestion.collector import Collector, record_baseline
from app.ingestion.status import collection_status
from factories import CLUB_ID, CLUB_NAME, OPPONENT_ID, match, player
from sqlalchemy import func, select
from sqlalchemy.orm import Session

LEAGUE = "clubs/matches:leagueMatch"
SEASON = "currentSeasonLeaderboard/search"


@pytest.fixture
def db(engine):
    with Session(engine) as session:
        yield session


def rows(db, model):
    db.rollback()  # See what the collector committed since the last read.
    db.expire_all()
    return db.scalars(select(model).order_by(model.id)).all()


def counts(db):
    db.rollback()
    return {
        model.__tablename__: db.scalar(select(func.count()).select_from(model))
        for model in (Match, ClubMatch, Player, ClubMembership, PlayerMatchStats)
    }


def test_first_run_backfills_everything(collector, ea, db, clock):
    ea.responses["clubs/matches:friendlyMatch"] = [match(3)]
    result = collector.run()

    assert (result.status, result.matches_synced) == ("success", True)
    assert (result.matches_inserted, result.player_stats_inserted) == (3, 6)
    assert counts(db) == {
        "matches": 3,
        "club_matches": 3,
        "players": 2,
        "club_memberships": 2,
        "player_match_stats": 6,
    }
    stored = {m.ea_match_id: m for m in rows(db, Match)}
    assert stored["9000001"].raw == match(1)
    assert stored["9000003"].api_match_type == "friendlyMatch"
    assert set(ea.requests) == set(ea.responses)

    [run] = rows(db, IngestionRun)
    assert (run.status, run.matches_inserted, run.finished_at) == ("success", 3, clock.now)
    assert run.endpoint_results[LEAGUE]["inserted_match_ids"] == ["9000001", "9000002"]


def test_repeating_identical_data_changes_nothing(collector, db, monkeypatch):
    collector.run()
    before = counts(db)
    monkeypatch.setattr(store, "store_match", lambda *_a, **_kw: pytest.fail("redundant write"))
    result = collector.run(force_aggregates=True)
    assert counts(db) == before
    assert (result.matches_inserted, result.matches_updated, result.snapshots_inserted) == (0, 0, 0)
    assert rows(db, MatchRevision) == []


def test_new_match_is_added_to_existing_history(collector, ea, db):
    collector.run()
    ea.responses[LEAGUE] = [match(3), match(2)]
    assert collector.run().matches_inserted == 1
    assert [m.ea_match_id for m in rows(db, Match)] == ["9000001", "9000002", "9000003"]


def test_changed_payload_updates_and_keeps_the_original(collector, ea, db):
    collector.run()
    revised = match(2, players={"501": player("Player1", goals="3", assists="")})
    ea.responses[LEAGUE] = [revised, match(1)]
    result = collector.run()

    assert (result.matches_inserted, result.matches_updated) == (0, 1)
    [revision] = rows(db, MatchRevision)
    assert revision.raw == match(2)
    stats = db.scalars(
        select(PlayerMatchStats)
        .join(ClubMatch)
        .join(Match)
        .join(Player)
        .where(Match.ea_match_id == "9000002")
        .order_by(Player.ea_player_id)
    ).all()
    assert stats[0].goals == 3
    assert stats[0].assists == 1  # Unknown never replaces known.
    assert len(stats) == 2  # A player missing from the new payload is kept.


def test_match_and_players_are_stored_atomically(collector, ea, db, monkeypatch):
    original = store._upsert_player

    def fail_on_second(session, club, parsed, played_at):
        if parsed.ea_player_id == "502":
            raise RuntimeError("crash")
        return original(session, club, parsed, played_at)

    monkeypatch.setattr(store, "_upsert_player", fail_on_second)
    with pytest.raises(RuntimeError):
        collector.run()
    assert set(counts(db).values()) == {0}
    [run] = rows(db, IngestionRun)
    assert (run.status, run.error_summary) == ("failed", "unexpected RuntimeError")

    monkeypatch.undo()
    assert collector.run().matches_inserted == 2


def test_one_failing_endpoint_does_not_stop_the_others(collector, ea, db):
    collector.run()
    ea.responses[LEAGUE] = httpx.Response(503)
    ea.responses["clubs/matches:playoffMatch"] = [match(5)]
    result = collector.run()
    assert (result.status, result.matches_synced, result.matches_inserted) == ("partial", False, 1)
    assert result.endpoint_results[LEAGUE]["http_status"] == 503
    assert len(rows(db, Match)) == 3
    assert "HTTP 503" in rows(db, IngestionRun)[-1].error_summary


def test_empty_answer_after_known_history_is_suspect(collector, ea, db):
    collector.run()
    ea.responses[LEAGUE] = []
    result = collector.run()
    assert result.endpoint_results[LEAGUE]["status"] == "suspect"
    assert not result.matches_synced
    assert len(rows(db, Match)) == 2


def test_blocked_cycle_stops_calling_ea(collector, ea):
    ea.responses["clubs/overallStats"] = httpx.Response(403)
    result = collector.run()
    assert result.blocked and not result.matches_synced
    assert ea.requests == ["clubs/info", "clubs/overallStats"]
    assert result.endpoint_results[LEAGUE]["status"] == "skipped"


@pytest.mark.parametrize(
    ("status", "pause", "attempts"), [(401, 900, 1), (403, 900, 1), (503, 7, 3)]
)
def test_final_retry_after_pauses_the_whole_cycle(collector, ea, status, pause, attempts):
    endpoint = "clubs/overallStats"
    ea.responses[endpoint] = httpx.Response(status, headers={"Retry-After": str(pause)})
    result = collector.run()
    assert result.blocked and result.retry_after == pause
    assert ea.requests == ["clubs/info", *([endpoint] * attempts)]
    assert result.endpoint_results[LEAGUE]["status"] == "skipped"


def test_stop_during_retry_interrupts_collection_without_more_requests(engine, ea, settings, db):
    ea.responses["clubs/overallStats"] = httpx.Response(429, headers={"Retry-After": "30"})
    waits = []

    def request_stop(delay):
        waits.append(delay)
        return True

    client = EAClient("common-gen5", transport=ea.transport, sleep=request_stop)
    try:
        result = Collector(engine, client, settings).run()
    finally:
        client.close()
    assert waits == [30]
    assert ea.requests == ["clubs/info", "clubs/overallStats"]
    assert result.status == "interrupted" and not result.matches_synced and not result.blocked
    [run] = rows(db, IngestionRun)
    assert run.status == "interrupted" and run.finished_at is not None
    assert run.endpoint_results["clubs/overallStats"]["attempts"] == 1


def test_unknown_club_fails_without_creating_it(collector, ea, db):
    ea.responses["clubs/info"] = httpx.Response(500, text="CLUBS_ERR_INVALID_CLUB_ID")
    assert collector.run().status == "failed"
    assert rows(db, Club) == []
    assert ea.requests == ["clubs/info"]


def test_malformed_match_is_kept_and_recovered_later(collector, ea, db, monkeypatch):
    bad = match(2)
    bad["timestamp"] = "yesterday"
    ea.responses[LEAGUE] = [bad, match(1)]
    result = collector.run()
    assert (result.matches_inserted, result.matches_rejected) == (1, 1)
    assert (result.status, result.matches_synced) == ("partial", False)
    [rejected] = rows(db, RejectedMatch)
    assert rejected.raw == bad
    assert collector.run().matches_rejected == 0  # The same payload is only recorded once.

    # A later release learns to read the payload, which EA no longer serves.
    ea.responses[LEAGUE] = [match(1)]
    original = parsing._parse_timestamp
    fixed = original(match(2)["timestamp"])
    monkeypatch.setattr(
        parsing, "_parse_timestamp", lambda v: fixed if v == "yesterday" else original(v)
    )
    assert collector.run().matches_inserted == 1
    assert rows(db, RejectedMatch)[0].resolved_at is not None


def test_unstorable_match_does_not_block_newer_ones(collector, ea, db):
    # PostgreSQL cannot represent NUL, in either the match or the rejected copy.
    bad = match(1, players={"501": player("bad\x00name")})
    ea.responses[LEAGUE] = [match(2), bad]
    result = collector.run()
    assert (result.matches_inserted, result.status) == (1, "partial")
    assert [m.ea_match_id for m in rows(db, Match)] == ["9000002"]


def test_gap_is_detected_when_the_window_no_longer_overlaps(collector, ea, db, settings, clock):
    collector.run()
    ea.responses[LEAGUE] = [match(n) for n in range(29, 19, -1)]
    result = collector.run()
    assert len(result.suspected_gaps) == 1
    assert result.matches_inserted == 10
    assert collector.run().suspected_gaps == []

    [gap] = collection_status(collector._engine, settings, clock.now)["suspected_gaps"]
    assert gap["match_type"] == "leagueMatch"
    assert gap["after"] < gap["before"]


def test_overlapping_window_is_not_a_gap(collector, ea):
    collector.run()
    ea.responses[LEAGUE] = [match(n) for n in range(11, 1, -1)]
    assert collector.run().suspected_gaps == []


def test_progression_snapshots_record_changes_over_time(collector, ea, db, clock):
    collector.run()
    start = clock.now
    clock.advance(300)
    collector.run()
    clock.advance(300)
    ea.responses["currentSeasonLeaderboard/search"][1]["points"] = "72"
    collector.run()

    first, second = db.scalars(
        select(ClubSnapshot)
        .where(ClubSnapshot.source_endpoint == "currentSeasonLeaderboard/search")
        .order_by(ClubSnapshot.observed_at)
    ).all()
    assert (first.leaderboard_points, first.division_code) == (69, 4)
    assert (first.observed_at, (first.last_observed_at - start).seconds) == (start, 300)
    assert (second.leaderboard_points, second.observed_at) == (72, clock.now)
    assert first.raw["clubId"] == CLUB_ID
    overall = db.scalar(
        select(ClubSnapshot).where(ClubSnapshot.source_endpoint == "clubs/overallStats")
    )
    assert (overall.win_streak, overall.skill_rating, overall.division_code) == (2, 1500, None)


def test_missing_season_entry_is_visible_but_not_a_failure(collector, ea):
    ea.responses["currentSeasonLeaderboard/search"] = []
    result = collector.run()
    assert result.status == "success"
    outcome = result.endpoint_results["currentSeasonLeaderboard/search"]
    assert outcome["status"] == "not_found"


def test_aggregates_are_polled_less_often(collector, ea, db, clock):
    collector.run()
    ea.requests.clear()
    clock.advance(300)
    collector.run()
    assert "members/stats" not in ea.requests and "clubs/info" not in ea.requests
    clock.advance(3300)
    collector.run()
    assert ea.requests.count("members/stats") == ea.requests.count("clubs/info") == 1
    scopes = [s.source_endpoint for s in rows(db, PlayerStatSnapshot)]
    assert sorted(scopes) == ["members/career/stats", "members/stats"]


def test_membership_reflects_the_member_list(collector, db):
    collector.run()  # The member list contains only Player1.
    active = dict(
        db.execute(select(Player.gamertag, ClubMembership.is_active).join(ClubMembership)).all()
    )
    assert active == {"Player1": True, "Player2": False}


def test_player_identity_survives_a_rename(collector, ea, db):
    collector.run()
    ea.responses[LEAGUE] = [match(3, players={"501": player("NewName")}), match(2)]
    collector.run()
    assert {p.ea_player_id: p.gamertag for p in rows(db, Player)}["501"] == "NewName"

    # An older match arriving late must not bring the old name back.
    ea.responses[LEAGUE] = [match(2), match(0, players={"501": player("Older")})]
    collector.run()
    assert {p.ea_player_id: p.gamertag for p in rows(db, Player)}["501"] == "NewName"
    assert len(rows(db, Player)) == 2


def test_two_tracked_clubs_share_one_match(collector, engine, ea, settings, db):
    collector.run()
    ea.responses["clubs/info"] = {OPPONENT_ID: {"name": "Opponent A"}}
    ea.responses["clubs/overallStats"] = [{"clubId": OPPONENT_ID}]
    client = EAClient("common-gen5", transport=ea.transport)
    other = Collector(engine, client, settings.model_copy(update={"ea_club_id": OPPONENT_ID}))
    assert other.run().matches_inserted == 2
    assert len(rows(db, Match)) == 2
    assert [m.result for m in rows(db, ClubMatch)] == ["win", "win", "loss", "loss"]


def test_only_one_worker_collects_at_a_time(collector, engine, ea, settings, db):
    with advisory_lock(engine, f"club-metrics:{settings.club_key}", 60) as acquired:
        assert acquired
        assert collector.run().status == "skipped"
    assert ea.requests == []
    assert collector.run().status == "success"


def test_interrupted_run_is_marked(collector, engine, settings, clock, db):
    db.add(IngestionRun(club_key=settings.club_key, started_at=clock.now, status="running"))
    db.commit()
    collector.run()
    assert [run.status for run in rows(db, IngestionRun)] == ["interrupted", "success"]


def test_status_reports_freshness(collector, engine, ea, settings, clock):
    assert not collection_status(engine, settings, clock.now)["healthy"]
    collector.run()
    synced = clock.now
    assert collection_status(engine, settings, synced)["healthy"]

    ea.responses[LEAGUE] = httpx.Response(503)
    clock.advance(1200)
    collector.run()
    report = collection_status(engine, settings, clock.now)
    assert not report["healthy"]
    assert report["last_successful_sync"] == synced
    assert report["last_run"]["status"] == "partial"
    assert report["matches"]["leagueMatch"]["count"] == 2


def test_baseline_is_kept_as_given(collector, engine, settings, clock, db):
    observation = {"division": 4, "points": 12, "note": "from the season screen"}
    with pytest.raises(LookupError):
        record_baseline(engine, settings, observation, clock.now)
    collector.run()
    record_baseline(engine, settings, copy.deepcopy(observation), clock.now)
    saved = db.scalar(select(ClubSnapshot).where(ClubSnapshot.source_endpoint == "manual:in_game"))
    assert (saved.raw, saved.division_code) == (observation, None)


def test_another_clubs_name_stops_the_cycle_before_anything_is_stored(
    engine, ea, settings: Settings, db, clock
):
    def run(name):
        client = EAClient("common-gen5", transport=ea.transport)
        named = settings.model_copy(update={"ea_club_name": name})
        ea.requests.clear()
        return Collector(engine, client, named, clock=clock).run()

    assert run("Someone Else").status == "failed"
    assert ea.requests == ["clubs/info"] and rows(db, Club) == []
    assert run(" example fc ").status == "success"
    # The stored name counts too, without waiting until the club is due to be verified again.
    assert run("Someone Else").status == "failed"
    assert ea.requests == ["clubs/info"]
    assert "EA_CLUB_NAME" in rows(db, IngestionRun)[-1].error_summary


@pytest.mark.parametrize("status", [403, 429, 500, 503])
def test_a_known_mismatch_stays_closed_until_ea_confirms_the_name(
    engine, ea, settings: Settings, db, clock, status
):
    def run(name):
        client = EAClient("common-gen5", transport=ea.transport, sleep=lambda _: None)
        named = settings.model_copy(update={"ea_club_name": name})
        clock.advance(7200)
        ea.requests.clear()
        return Collector(engine, client, named, clock=clock).run()

    assert run("").status == "success"
    [stored] = rows(db, Club)
    ea.responses["clubs/info"] = httpx.Response(status)
    result = run("Someone Else")
    assert set(ea.requests) == {"clubs/info"}
    assert (result.status, result.matches_synced) == ("failed", False)
    assert [club.name for club in rows(db, Club)] == [stored.name]
    if status == 503:
        # A club whose stored name is the intended one is still collected meanwhile.
        result = run(stored.name)
        assert (result.status, result.matches_synced) == ("partial", True)
        # So is the renamed club, once EA answers with the new name.
        ea.responses["clubs/info"] = {CLUB_ID: {"clubId": int(CLUB_ID), "name": "Someone Else"}}
        assert run("Someone Else").status == "success"


def test_only_the_intended_club_is_ever_requested(collector, ea, db, clock):
    """Every request of every kind of cycle, including retries after a failure."""
    clock.now = datetime.fromtimestamp(match(2)["timestamp"], UTC) + timedelta(minutes=5)
    collector.run()
    ea.responses[LEAGUE] = [match(3), match(2), match(1)]
    failures = iter([503, 503])

    def flaky(_request):
        status = next(failures, 200)
        return httpx.Response(status, json=[{"clubId": CLUB_ID, "wins": "1"}])

    ea.responses["clubs/overallStats"] = flaky
    clock.advance(3600)
    assert collector.run(force_aggregates=True).status == "success"
    assert ea.requests.count("clubs/overallStats") == 4  # One, then two retries of another.
    for endpoint, asked in zip(ea.requests, ea.asked, strict=True):
        assert asked["platform"] == "common-gen5"
        # The season search takes a name. Only our own entry of its answer is kept.
        club = asked.get("clubIds") or asked.get("clubId") or asked.get("clubName")
        assert club == (CLUB_NAME if endpoint == SEASON else CLUB_ID)
    assert db.scalar(select(func.count()).select_from(OpponentSnapshot)) == 0


def test_a_request_about_another_club_is_never_sent(ea):
    client = EAClient("common-gen5", transport=ea.transport)
    client.start_budget(60, club_id=CLUB_ID)
    for request in (client.club_info, client.overall_stats, client.member_stats):
        with pytest.raises(EAScopeError):
            request(OPPONENT_ID)
    assert ea.requests == []


def test_recovered_rejection_cannot_replace_a_newer_correction(collector, ea, db, monkeypatch):
    bad = match(2)
    bad["timestamp"] = "old"
    ea.responses[LEAGUE] = [bad, match(1)]
    collector.run()
    corrected = match(2, goals=(4, 1))
    ea.responses[LEAGUE] = [corrected, match(1)]
    collector.run()

    # The older payload becomes readable after the corrected version leaves EA's window.
    ea.responses[LEAGUE] = [match(1)]
    original = parsing._parse_timestamp
    monkeypatch.setattr(
        parsing, "_parse_timestamp", lambda v: original(corrected["timestamp"] if v == "old" else v)
    )
    assert collector.run().matches_updated == 0
    assert rows(db, Match)[-1].raw == corrected
    assert rows(db, ClubMatch)[-1].goals_for == 4
    assert rows(db, RejectedMatch)[0].resolved_at is not None


def test_shared_match_correction_updates_both_tracked_sides(collector, ea, db, engine, settings):
    ea.responses[LEAGUE] = [match()]
    collector.run()
    ea.responses["clubs/info"][OPPONENT_ID] = {"name": "Opponent A"}
    other = Collector(
        engine,
        EAClient("common-gen5", transport=ea.transport),
        settings.model_copy(update={"ea_club_id": OPPONENT_ID}),
    )
    other.run()
    revised = match(goals=(4, 2))
    revised["players"][OPPONENT_ID]["901"]["goals"] = "1"
    ea.responses[LEAGUE] = [revised]
    collector.run()
    other.run()
    assert [(m.goals_for, m.goals_against) for m in rows(db, ClubMatch)] == [(4, 2), (2, 4)]
    assert len(rows(db, MatchRevision)) == 1
    assert [s.goals for s in rows(db, PlayerMatchStats)] == [2, 1, 1]


def test_incomplete_roster_is_visible_even_on_repeat(collector, ea, db, engine, settings, clock):
    ea.responses[LEAGUE] = [match(players={})]
    for _ in range(2):
        result = collector.run()
        assert not result.matches_synced
        assert result.endpoint_results[LEAGUE]["status"] == "suspect"
    assert rows(db, Match)[0].raw == match(players={})
    assert not collection_status(engine, settings, clock.now)["healthy"]
    ea.responses[LEAGUE] = [match()]
    assert collector.run().matches_synced
    assert len(rows(db, PlayerMatchStats)) == 2


def test_nullable_stat_warnings_remain_visible_on_repeat(collector, ea, engine, settings, clock):
    ea.responses[LEAGUE] = [match(players={"501": player(shots="-1")})]
    for _ in range(2):
        result = collector.run()
        assert result.matches_synced
        assert result.endpoint_results[LEAGUE]["warnings"] == {
            "9000001": ["unusable player statistics: shots"]
        }
        report = collection_status(engine, settings, clock.now)
        assert report["last_run"]["matches_with_warnings"] == 1


def test_partial_member_list_does_not_mark_players_inactive(collector, ea, db):
    collector.run()
    ea.responses["members/stats"]["members"] = [{"name": "Player2"}, {}]
    result = collector.run(force_aggregates=True)
    assert result.status == "partial" and result.matches_synced
    assert [m.is_active for m in rows(db, ClubMembership)] == [True, False]


def test_missing_name_is_unknown_and_can_be_filled_by_an_older_match(collector, ea, db):
    ea.responses[LEAGUE] = [match(2, players={"501": player("")})]
    collector.run()
    assert rows(db, ClubMembership)[0].is_active is None
    ea.responses[LEAGUE].append(match(1, players={"501": player("Player1")}))
    collector.run(force_aggregates=True)
    assert rows(db, Player)[0].gamertag == "Player1"
    assert rows(db, ClubMembership)[0].is_active is True


@pytest.mark.parametrize("bad_count", ["?", "-1"])
def test_unusable_progression_does_not_confirm_a_snapshot(collector, ea, db, clock, bad_count):
    collector.run()
    first = clock.now
    clock.advance(300)
    ea.responses["clubs/overallStats"] = [{"clubId": CLUB_ID, "gamesPlayed": bad_count}]
    result = collector.run()
    assert result.matches_synced and result.status == "partial"
    overall = [s for s in rows(db, ClubSnapshot) if s.source_endpoint == "clubs/overallStats"]
    assert len(overall) == 1 and overall[0].last_observed_at == first


def test_progression_keeps_valid_fields_and_raw_negative_counts(collector, ea, db):
    raw = ea.responses["clubs/overallStats"][0]
    raw.update(wins="-1", promotions="-3", wstreak="-5")
    collector.run()
    overall = db.scalar(select(ClubSnapshot).filter_by(source_endpoint="clubs/overallStats"))
    assert overall.raw == raw and overall.games_played == 100
    assert overall.wins is overall.promotions is overall.win_streak is None


def test_no_reverse_gap_for_late_match(collector, ea):
    collector.run()
    ea.responses[LEAGUE] = [match(0)]
    result = collector.run()
    assert result.suspected_gaps == []
    assert result.matches_inserted == 1


def test_wrong_category_cannot_silently_revise_match(collector, ea, db):
    collector.run()
    ea.responses["clubs/matches:playoffMatch"] = [match(1, goals=(5, 1))]
    result = collector.run()
    assert not result.matches_synced
    assert rows(db, Match)[0].raw == match(1)
    assert len(rows(db, RejectedMatch)) == 1


def test_bad_match_id_cannot_abort_the_window(collector, ea, db):
    collector.run()
    ea.responses[LEAGUE] = [{**match(4), "matchId": "bad\x00id"}, match(3)]
    result = collector.run()
    assert result.status == "partial"
    assert rows(db, Match)[-1].raw == match(3)
