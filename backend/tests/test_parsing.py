from datetime import UTC, datetime
from decimal import Decimal

import pytest
from app.ea.parsing import (
    MatchParseError,
    content_hash,
    parse_match,
    to_flag,
    to_int,
    to_rating,
)
from factories import BASE_TIME, CLUB_ID, NO_FLAGS, OPPONENT_ID, match, player


def test_match_is_normalized():
    raw = match(1)
    parsed = parse_match(raw, CLUB_ID)
    assert parsed.ea_match_id == "9000001"
    assert parsed.played_at == datetime.fromtimestamp(BASE_TIME + 3600, UTC)
    assert parsed.raw is raw
    assert parsed.warnings == []
    assert parsed.club == {
        "opponent_ea_club_id": OPPONENT_ID,
        "opponent_name": "Opponent A",
        "goals_for": 3,
        "goals_against": 1,
        "result": "win",
        "result_source": "ea",
        "won_by_dnf": False,
        "lost_by_dnf": False,
    }
    # Opponents stay in the raw payload only.
    assert [p.ea_player_id for p in parsed.players] == ["501", "502"]
    stats = parsed.players[0].stats
    assert parsed.players[0].gamertag == "Player1"
    assert (stats["rating"], stats["goals"], stats["man_of_the_match"]) == (
        Decimal("8.70"),
        2,
        True,
    )
    assert (stats["passes_attempted"], stats["passes_completed"]) == (20, 15)
    assert (stats["tackles_attempted"], stats["tackles_completed"]) == (6, 2)


def test_missing_and_invalid_statistics_are_unknown_not_zero():
    broken = player(goals="", rating="NaN", shots="many", mom="7", pos="")
    del broken["assists"]
    parsed = parse_match(match(players={"501": broken}), CLUB_ID)
    stats = parsed.players[0].stats
    for column in ("goals", "rating", "shots", "man_of_the_match", "position", "assists"):
        assert stats[column] is None, column
    assert stats["saves"] == 0
    assert "assists" in parsed.warnings[0]


def test_unknown_fields_are_tolerated():
    raw = match(players={"501": player(brandNew="1")})
    raw["brandNew"] = {}
    assert parse_match(raw, CLUB_ID).players[0].stats["raw"]["brandNew"] == "1"


def test_negative_counts_and_invalid_participants_are_not_facts():
    raw = match(goals=(-1, 2), players={"501": player(goals="-1", secondsPlayed="-20"), " ": {}})
    parsed = parse_match(raw, CLUB_ID)
    assert parsed.club["goals_for"] is None
    assert len(parsed.players) == 1
    assert parsed.players[0].stats["seconds_played"] is None
    assert parsed.players[0].stats["goals"] is None
    assert parsed.raw == raw


@pytest.mark.parametrize(
    ("goals", "expected"), [((2, 0), "win"), ((0, 2), "loss"), ((1, 1), "draw")]
)
def test_friendly_results_come_from_the_score(goals, expected):
    parsed = parse_match(match(goals=goals, flags=(NO_FLAGS, NO_FLAGS)), CLUB_ID)
    assert (parsed.club["result"], parsed.club["result_source"]) == (expected, "score")


def test_contradictory_or_missing_result_flags_are_unknown():
    both = {"wins": "1", "losses": "1", "ties": "0"}
    assert parse_match(match(flags=(both, both)), CLUB_ID).club["result"] is None
    raw = match()
    del raw["clubs"][CLUB_ID]["wins"], raw["clubs"][CLUB_ID]["losses"]
    assert parse_match(raw, CLUB_ID).club["result"] is None


def test_dnf_is_reported_from_each_side():
    raw = match()
    raw["clubs"][CLUB_ID]["winnerByDnf"] = "1"
    ours, theirs = parse_match(raw, CLUB_ID).club, parse_match(raw, OPPONENT_ID).club
    assert (ours["won_by_dnf"], ours["lost_by_dnf"]) == (True, False)
    assert (theirs["won_by_dnf"], theirs["lost_by_dnf"]) == (False, True)


@pytest.mark.parametrize(
    "change",
    [
        {"matchId": None},
        {"matchId": ""},
        {"timestamp": None},
        {"timestamp": BASE_TIME * 1000},
        {"clubs": {}},
        {"clubs": None},
    ],
)
def test_unidentifiable_matches_are_rejected(change):
    with pytest.raises(MatchParseError):
        parse_match({**match(), **change}, CLUB_ID)
    with pytest.raises(MatchParseError):
        parse_match(None, CLUB_ID)


def test_match_without_participants_is_kept_with_a_warning():
    parsed = parse_match(match(players={}), CLUB_ID)
    assert (parsed.players, parsed.warnings) == ([], ["no participants"])


def test_hash_ignores_volatile_parts_only():
    first, second = match(), match()
    second["timeAgo"] = {"number": 9, "unit": "days"}
    second["clubs"][CLUB_ID]["details"]["name"] = "Renamed FC"
    assert content_hash(first) == content_hash(second)
    second["clubs"][CLUB_ID]["goals"] = "4"
    assert content_hash(first) != content_hash(second)


def test_scalar_conversion():
    assert [to_int(v) for v in ("7", 7, "-1", "", None, "7.5", True, 1.0, str(2**31))] == [
        7, 7, -1, None, None, None, None, None, None,
    ]  # fmt: skip
    assert [to_flag(v) for v in ("0", "1", "2", None)] == [False, True, None, None]
    assert [to_rating(v) for v in ("0", "10.00", "10.1", "Infinity", "", None)] == [
        Decimal(0), Decimal(10), None, None, None, None,
    ]  # fmt: skip
