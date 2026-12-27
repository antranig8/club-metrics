"""Classification and the evidence report on collected data, using PostgreSQL."""

import hashlib
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import app.main as cli
import httpx
import pytest
from app.db.models import ClubSnapshot, MatchClassification, OpponentSnapshot
from app.ingestion.collector import record_baseline
from app.judging.classification import category, classify_club, completion, current_classifications
from app.judging.evidence import configured_club, evidence_report
from app.judging.observations import check_observation
from app.judging.participation import assess
from app.judging.policy import DEFAULT_POLICY, MatchKey, Policy, load_policy
from app.judging.statistics import CATALOGUE
from factories import CLUB_ID, LEAGUE_LOSS, LEAGUE_WIN, OPPONENT_ID, match, player
from sqlalchemy import select
from sqlalchemy.orm import Session

LEAGUE = "clubs/matches:leagueMatch"
SEASON = "currentSeasonLeaderboard/search"
WIN, LOSS = (LEAGUE_WIN, LEAGUE_LOSS), (LEAGUE_LOSS, LEAGUE_WIN)
PROPOSAL = load_policy(DEFAULT_POLICY)
NOW = datetime(2026, 12, 1, tzinfo=UTC)


def season_entry(ea, *, wins=0, losses=0, points=0, promotions=0, division=6):
    entry = ea.responses[SEASON][1] | {
        "currentDivision": str(division),
        "points": str(points),
        "gamesPlayed": str(wins + losses),
        "wins": str(wins),
        "losses": str(losses),
        "ties": "0",
        "promotions": str(promotions),
        "relegations": "0",
    }
    ea.responses[SEASON] = [entry]


def current(engine, club_id, aspect):
    with Session(engine) as session:
        latest = current_classifications(club_id).order_by(MatchClassification.club_match_id)
        rows = session.scalars(latest).all()
        return {
            row.club_match_id: (row.value, row.certainty, row.source)
            for row in rows
            if row.aspect == aspect
        }


@pytest.fixture
def promoted(collector, ea, engine, settings) -> int:
    """Three wins reach the threshold, a loss and a win follow in the promotion phase."""
    ea.responses[LEAGUE] = [match(n, flags=LOSS if n == 4 else WIN) for n in range(1, 6)]
    season_entry(ea, wins=4, losses=1, points=7, promotions=1, division=5)
    collector.run()
    return configured_club(engine, settings)


def test_complete_season_is_classified_and_rerun_adds_nothing(promoted, engine):
    classify_club(engine, promoted, NOW)
    league, promotion = ("league", "inferred", "rules"), ("promotion", "inferred", "rules")
    assert list(current(engine, promoted, "phase").values()) == [league] * 3 + [promotion] * 2
    outcomes = [value for value, *_ in current(engine, promoted, "progression").values()]
    assert outcomes == ["no_change"] * 4 + ["promoted"]
    assert not classify_club(engine, promoted, NOW)


def test_owner_statements_win_and_every_version_is_kept(promoted, engine, settings):
    classify_club(engine, promoted, NOW)
    raw = {"matches": {match(1)["matchId"]: "promotion", "unknown-match": "league"}}
    record_baseline(engine, settings, raw, NOW)
    classify_club(engine, promoted, NOW)
    assert next(iter(current(engine, promoted, "phase").values())) == (
        "promotion",
        "verified",
        "owner",
    )
    record_baseline(engine, settings, {"matches": {match(1)["matchId"]: None}}, NOW)
    classify_club(engine, promoted, NOW)
    with Session(engine) as session:
        history = session.execute(
            select(MatchClassification.value, MatchClassification.source)
            .where(MatchClassification.club_match_id == 1, MatchClassification.aspect == "phase")
            .order_by(MatchClassification.id)
        ).all()
    assert history == [("league", "rules"), ("promotion", "owner"), ("league", "rules")]


def test_unaligned_counters_leave_phases_unavailable(collector, engine, settings):
    collector.run()  # The factory's counters cover 40 matches with no readable position.
    club_id = configured_club(engine, settings)
    with Session(engine) as session, session.begin():
        for row in session.scalars(select(ClubSnapshot)):
            row.games_played = None
    classify_club(engine, club_id, NOW)
    assert set(current(engine, club_id, "phase").values()) == {(None, "unavailable", None)}
    assert set(current(engine, club_id, "category").values()) == {("league", "verified", "api")}


def test_category_and_completion_keep_doubt():
    raw = match()
    raw["clubs"][CLUB_ID]["matchType"] = "3"
    raw["clubs"][OPPONENT_ID]["matchType"] = "3"
    assert category("leagueMatch", raw).certainty == "ambiguous"
    assert category("playoffMatch", raw).value == "playoff"
    assert completion(True, False).value == "opponent_forfeit"
    assert completion(False, None).certainty == "unavailable"
    assert completion(True, True).certainty == "ambiguous"


def test_uncorroborated_category_cannot_establish_progression(collector, engine, ea, settings):
    row = match()
    del row["clubs"][CLUB_ID]["matchType"]
    assert category("leagueMatch", row).value is None
    row["clubs"][CLUB_ID]["matchType"] = "3"
    ea.responses[LEAGUE] = [row]
    season_entry(ea, wins=1, points=3)
    collector.run()
    club = configured_club(engine, settings)
    classify_club(engine, club, NOW)
    report = evidence_report(engine, club, PROPOSAL)
    assert report["matches"][0]["phase"]["certainty"] == "unavailable"
    assert report["players"][0]["not_counted"] == {"category_unknown": 1}


def test_pending_owner_correction_invalidates_old_phase(promoted, engine, settings):
    classify_club(engine, promoted, NOW)
    old = evidence_report(engine, promoted, PROPOSAL)
    record_baseline(engine, settings, {"matches": {match(1)["matchId"]: "promotion"}}, NOW)
    pending = evidence_report(engine, promoted, PROPOSAL)
    assert pending["classification_needed"] and "phase" not in pending["matches"][0]
    assert pending["input_fingerprint"] != old["input_fingerprint"]
    classify_club(engine, promoted, NOW)
    assert evidence_report(engine, promoted, PROPOSAL)["matches"][0]["phase"]["source"] == "owner"


def test_revision_cannot_count_a_retained_row_or_stale_completion(collector, ea, engine, settings):
    collector.run()
    club = configured_club(engine, settings)
    classify_club(engine, club, NOW)
    latest = ea.responses[LEAGUE][0]
    del latest["players"][CLUB_ID]["502"]
    latest["clubs"][CLUB_ID]["winnerByDnf"] = "1"
    collector.run()
    report = evidence_report(engine, club, PROPOSAL)
    assert report["classification_needed"] and "completion" not in report["matches"][-1]
    assert report["players"][1]["not_counted"] == {"absent_from_current_revision": 1}
    assert report["players"][1]["appearances"] == {"eligible": 1, "undecided": 1}


def test_report_period_excludes_later_names_and_flags(collector, ea, engine, settings):
    ea.responses[LEAGUE][0]["players"][CLUB_ID]["501"] = player("Later", userResult="6")
    collector.run()
    club = configured_club(engine, settings)
    classify_club(engine, club, NOW)
    end = datetime.fromtimestamp(match(2)["timestamp"], UTC)
    report = evidence_report(engine, club, PROPOSAL.model_copy(update={"period_end": end}))
    assert report["coverage"]["matches"] == 1
    assert report["players"][0]["gamertag"] == "Player1"
    assert report["players"][0]["possible_early_exits"] == 0


def test_repeat_opponent_is_post_match_only_and_future_fixtures_are_skipped(
    collector, ea, engine, settings, clock
):
    clock.now = datetime.fromtimestamp(match(2)["timestamp"], UTC)
    ea.responses[LEAGUE].append(match(3))
    ea.responses["clubs/overallStats"].append({"clubId": OPPONENT_ID, "skillRating": "1500"})
    collector.run()
    assert ea.requests.count("clubs/overallStats") == 2
    club = configured_club(engine, settings)
    classify_club(engine, club, NOW)
    report = evidence_report(engine, club, PROPOSAL)
    assert report["coverage"]["with_post_match_rating"] == 2
    assert all(m["opponent_strength"] is None for m in report["matches"])


def test_opponents_are_observed_once_and_only_while_recent(collector, ea, engine, clock):
    own = ea.responses["clubs/overallStats"]
    broken = {"3001"}

    def totals(request):
        club_id = request.url.params["clubIds"]
        if club_id in broken:
            return httpx.Response(200, json=[])
        return httpx.Response(200, json=[own[0] | {"clubId": club_id, "skillRating": "1234"}])

    ea.responses["clubs/overallStats"] = totals
    clock.now = datetime.fromtimestamp(match(2)["timestamp"], UTC) + timedelta(minutes=5)
    old, unreadable = match(-40), match(1)
    for section in ("clubs", "players", "aggregate"):
        unreadable[section]["3001"] = unreadable[section].pop(OPPONENT_ID)
    ea.responses[LEAGUE] = [match(2), unreadable, old]

    result = collector.run()
    assert result.status == "success"
    assert result.endpoint_results["clubs/overallStats:opponents"]["fetched"] == 1
    broken.clear()
    collector.run()
    requests = len(ea.requests)
    collector.run()
    assert ea.requests[requests:].count("clubs/overallStats") == 1  # Only its own totals.
    with Session(engine) as session:
        assert session.scalars(select(OpponentSnapshot.skill_rating)).all() == [1234, 1234]


def test_evidence_report_counts_without_ranking(promoted, engine):
    assert evidence_report(engine, promoted, PROPOSAL)["classification_needed"]
    classify_club(engine, promoted, NOW)
    report = evidence_report(engine, promoted, PROPOSAL)
    assert not report["classification_needed"]
    assert report["policy"]["undecided"] == ["period_start", "period_end"]
    assert report["coverage"]["phase"] == {"inferred: league": 3, "inferred: promotion": 2}
    assert [p["player_id"] for p in report["players"]] == [1, 2]
    first = report["players"][0]
    assert first["appearances"] == {"eligible": 5}
    assert first["equivalent_full_matches"] == 5.0
    again = evidence_report(engine, promoted, PROPOSAL)
    assert again["input_fingerprint"] == report["input_fingerprint"]
    text = json.dumps(report, default=str)
    assert "score" not in text.replace("scores", "")


def judge(policy, raw=None, **changes):
    raw = raw or player()
    facts = {"played_at": NOW, "category": "league", "completion": "completed", "clock": 5400}
    facts["match_key"] = MatchKey("test", "platform", "1")
    facts |= {"seconds": int(raw["secondsPlayed"]), "participation": assess(raw, 5400)} | changes
    return policy.judge_appearance(**facts)


def test_pilot_exclusion_survives_custom_policy_replay_and_revision(
    collector, ea, engine, settings, monkeypatch
):
    latest = ea.responses[LEAGUE][0]
    key = MatchKey(settings.ea_game_edition, settings.ea_platform, latest["matchId"])
    fingerprint = PROPOSAL.fingerprint
    digest = hashlib.sha256(json.dumps(key).encode()).hexdigest()
    monkeypatch.setattr("app.judging.policy.PILOT_DIGEST", digest)
    assert PROPOSAL.fingerprint != fingerprint
    assert key._replace(platform="other").award_exclusion is None
    assert key._replace(edition="other").award_exclusion is None
    assert judge(PROPOSAL, match_key=key, category=None) == ("excluded", "technical_pilot")
    latest["players"][CLUB_ID]["502"].update(secondsPlayed="0", userResult="11")
    collector.run()
    club = configured_club(engine, settings)
    custom = Policy(name="all", status="proposal")
    for revision in (False, True):
        if revision:
            del latest["players"][CLUB_ID]["502"]
        collector.run()
        report = evidence_report(engine, club, custom)
        ordinary, pilot = report["matches"]
        assert ordinary["award_exclusion"] is None
        assert pilot["award_exclusion"] == "technical_pilot"
        assert len(pilot["participants"]) == 2
        assert all(p["verdict"] == "excluded" for p in pilot["participants"])
        for person in report["players"]:
            assert person["appearances"] == {"eligible": 1, "excluded": 1}
            assert person["not_counted"] == {"technical_pilot": 1}
        if not revision:
            assert report["players"][1]["possible_early_exits"] == 1
            assert pilot["participants"][1]["participation"] == "unrecorded"


def test_policy_separates_excluded_from_undecided():
    assert judge(PROPOSAL) == ("eligible", None)
    # Zero seconds is missing evidence. It proves neither absence nor a poor performance.
    assert judge(PROPOSAL, player(secondsPlayed="0")) == ("undecided", "no_playing_time_recorded")
    assert judge(PROPOSAL, category="friendly") == ("excluded", "category_not_included")
    assert judge(PROPOSAL, category=None)[0] == "undecided"
    assert judge(PROPOSAL, seconds=None)[0] == "undecided"
    period = PROPOSAL.model_copy(update={"period_start": NOW + timedelta(days=1)})
    assert judge(period) == ("excluded", "outside_period")
    open_policy = Policy(name="empty", status="proposal")
    assert judge(open_policy, category="friendly", completion=None)[0] == "eligible"


def test_early_endings_and_short_play_count_unless_a_test_filters_them():
    short, left_early = player(secondsPlayed="600"), player(secondsPlayed="600", userResult="6")
    for ending in ("completed", "club_forfeit", "opponent_forfeit", None):
        assert judge(PROPOSAL, short, completion=ending, clock=600) == ("eligible", None)
        assert judge(PROPOSAL, left_early, completion=ending) == ("eligible", None)
    limits = {"minimum_forfeit_seconds": 2700, "minimum_player_seconds": 900}
    filtered = PROPOSAL.model_copy(update=limits)
    assert judge(filtered, short) == ("excluded", "too_little_playing_time")
    assert judge(filtered, completion="club_forfeit", clock=600)[1] == "forfeited_too_early"
    assert judge(filtered, completion="club_forfeit", clock=4000)[0] == "eligible"
    assert judge(filtered, completion=None) == ("undecided", "completion_unknown")


def test_policy_files_are_strict(tmp_path):
    path = tmp_path / "policy.toml"
    path.write_text('name = "x"\nstatus = "proposal"\ngoal_weight = 3\n')
    with pytest.raises(ValueError, match="goal_weight"):
        load_policy(path)
    path.write_text('name = "x"\nstatus = "approved"\n')
    with pytest.raises(ValueError, match="must decide"):
        load_policy(path)
    path.write_text('name = "x"\nstatus = "proposal"\nminimum_appearances = 10\n')
    with pytest.raises(ValueError, match="minimum_appearances"):
        load_policy(path)
    changed = PROPOSAL.model_copy(update={"minimum_player_seconds": 1})
    assert changed.fingerprint != PROPOSAL.fingerprint


def test_a_policy_is_complete_with_a_period_and_categories():
    assert (PROPOSAL.status, PROPOSAL.categories) == ("proposal", {"league", "playoff"})
    window = {"period_start": NOW, "period_end": NOW + timedelta(days=31)}
    approved = Policy(name="x", status="approved", categories=["league", "playoff"], **window)
    assert approved.undecided == []
    with pytest.raises(ValueError, match="categories"):
        Policy(name="x", status="approved", **window)
    for change in (
        {"categories": ["friendly"]},
        {"minimum_player_seconds": 1},
        {"minimum_forfeit_seconds": 2},
    ):
        with pytest.raises(ValueError, match="approved coverage"):
            Policy.model_validate(approved.model_dump() | change)


def test_policy_identity_distinguishes_no_filter_from_empty_selection():
    unrestricted = Policy(name="draft", status="proposal")
    empty = Policy(name="draft", status="proposal", categories=[])
    assert judge(unrestricted) != judge(empty)
    assert unrestricted.fingerprint != empty.fingerprint
    with pytest.raises(ValueError):
        Policy(name="draft", status="proposal", minimum_player_seconds=True)


@pytest.mark.parametrize(
    "raw",
    [
        ["not an object"],
        {"phase": "promotion"},
        {"phase": "cup", "observed_at": "2026-11-30T12:00:00Z"},
        {"observed_at": "2026-11-30T12:00:00"},
        {"observed_at": "2027-01-01T00:00:00Z"},
        {"matches": {"1": "final"}},
    ],
)
def test_misleading_observations_are_refused(raw):
    with pytest.raises(ValueError, match=r": |future|observed_at"):
        check_observation(raw, NOW)


def test_free_form_observations_are_still_accepted():
    check_observation({"division": 4, "note": "from the season screen"}, NOW)


def test_documented_pilot_declaration_can_be_saved():
    plan = (Path(__file__).parents[2] / "docs" / "phase-3b.md").read_text(encoding="utf-8")
    declaration = json.loads(plan.split("```json")[1].split("```")[0])
    observation = check_observation(declaration, datetime(2027, 1, 1, tzinfo=UTC))
    assert (observation.phase, observation.screens) == ("league", {})
    assert set(declaration["pilot"]["statistics"]) <= {s.name for s in CATALOGUE}


def test_commands(promoted, engine, monkeypatch, capsys, database_url, tmp_path):
    monkeypatch.setenv("DATABASE_URL", database_url)
    monkeypatch.setenv("EA_CLUB_ID", CLUB_ID)
    monkeypatch.setattr(cli, "make_engine", lambda _: engine)
    assert cli.main(["classify"]) == 0
    assert json.loads(capsys.readouterr().out)["new_conclusions"]["phase"] == 5
    assert cli.main(["evidence"]) == 0
    assert json.loads(capsys.readouterr().out)["coverage"]["matches"] == 5
    path = tmp_path / "observation.json"
    path.write_text('{"phase": "promotion"}')
    assert cli.main(["baseline", str(path)]) == 1
    assert "observed_at" in capsys.readouterr().err
