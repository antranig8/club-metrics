import pytest
from app.ea.events import parse_events
from app.ea.parsing import missing_and_invalid
from app.judging.participation import assess, human_players, match_clock, measure
from app.judging.statistics import CATALOGUE, VERIFIED
from factories import CLUB_ID, OPPONENT_ID, match, player

# Agrees with the factory's 2 goals, 1 assist, 4 shots and 15 of 20 passes.
EVENTS = "214:2,11:1,217:3,218:1,215:14,216:5"
NAMED = ("goals", "assists", "shots", "passattempts", "passesmade", "tackleattempts")
NAMED += ("tacklesmade", "saves")


def with_events(first: str = EVENTS, second: str = "153:1", **overrides):
    return player(match_event_aggregate_0=first, match_event_aggregate_1=second, **overrides)


def test_events_add_up_across_buckets():
    raw = player(match_event_aggregate_0="215:4,6:1", match_event_aggregate_3="215:2")
    assert parse_events(raw) == {215: 6, 6: 1}


@pytest.mark.parametrize("text", [None, "215", "215:x", "a:1", "215:-1", "-1:3", 7])
def test_unreadable_events_are_unknown_not_zero(text):
    assert parse_events(player(match_event_aggregate_1=text)) is None


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        (with_events(), "reconciled"),
        (with_events(passesmade="13"), "reconciled"),
        (with_events(passesmade="9"), "conflicting"),
        (with_events(goals="1"), "conflicting"),
        (with_events(passesmade="60", passattempts="70"), "inflated"),
        (with_events(passesmade="60", passattempts="70", goals="3"), "inflated"),
        (with_events(passesmade="60", passattempts="70", goals="1"), "conflicting"),
        (with_events(goals="3"), "conflicting"),
        (with_events(goals=None), "unchecked"),
        (with_events(**dict.fromkeys(NAMED, "0")), "withheld"),
        (with_events("", ""), "unchecked"),
        (with_events("oops", ""), "unchecked"),
    ],
)
def test_named_statistics_are_checked_against_events(raw, expected):
    assert assess(raw, 5400).statistics == expected


def test_unrecorded_time_differs_from_unknown_and_from_zero_output():
    absent = assess(player(secondsPlayed="0", rating="3.00"), 5400)
    assert (absent.status, absent.statistics) == ("unrecorded", "none")
    unknown = assess(player(secondsPlayed=None), 5400)
    assert (unknown.status, unknown.clock_share) == ("unknown", None)
    partial = assess(with_events(secondsPlayed="2700", userResult="6"), 5400)
    assert (partial.status, partial.clock_share, partial.left_early) == ("played", 0.5, True)


def test_missing_and_invalid_values_are_told_apart():
    raw = player(goals="-1", assists=None, rating="0.00")
    del raw["saves"]
    missing, invalid = missing_and_invalid(raw)
    assert set(missing) == {"assists", "saves"}
    assert "goals" in invalid


def test_match_context_ignores_people_who_never_played():
    raw = match(players={"501": player(), "502": player(secondsPlayed="0")})
    raw["players"][OPPONENT_ID]["901"]["secondsPlayed"] = "5500"
    assert match_clock(raw) == 5500
    assert human_players(raw, CLUB_ID) == 1
    assert human_players(raw, "unknown") is None


def test_partial_rosters_cannot_establish_a_headcount():
    for malformed in (["unexpected"], {CLUB_ID: {}}, {CLUB_ID: {"1": player(secondsPlayed="?")}}):
        assert human_players({"players": malformed}, CLUB_ID) is None
        assert match_clock({"players": malformed}) is None


def test_uncertain_exit_and_unrelated_events_do_not_verify_low_output():
    raw = with_events("6:4", "", userResult="?", **dict.fromkeys(NAMED, "0"))
    assert assess(raw, 5400).statistics == "unchecked"
    assert assess(raw, 5400).left_early is None
    assert assess(player(secondsPlayed="0", userResult="6"), 5400).left_early is True


def test_conflicts_are_local_to_a_field_and_do_not_depend_on_role():
    for role in ("defender", "goalkeeper", "forward", "midfielder"):
        row = with_events(pos=role, assists="0", passesmade="13", goals=None)
        assert assess(row, 5400).comparisons == {
            "goals": "unchecked",
            "assists": "conflicting",
            "shots": "exact",
            "passes_completed": "within_tolerance",
            "passes_attempted": "exact",
        }


def measured(raw):
    return measure(raw, assess(raw, 5400))


def test_a_surplus_is_kept_for_research_and_never_becomes_a_measurement():
    """It may be work through other characters. Good actions and mistakes are treated alike."""
    own = measured(with_events())
    good = measured(with_events(passesmade="60", passattempts="65", tacklesmade="9"))
    mistakes = measured(with_events(passattempts="65", tackleattempts="30"))
    for found in (good, mistakes):
        assert found["passes_attempted"]["value"] is None
        assert (found["passes_attempted"]["named"], found["passes_attempted"]["events"]) == (65, 20)
        assert found["tackles_attempted"]["value"] is found["tackles_completed"]["value"] is None
        for name, entry in found.items():
            assert entry["value"] in (None, own[name]["value"])


def test_only_verified_and_undisputed_counts_get_a_value():
    found = measured(with_events("6:3," + EVENTS))
    assert {name for name, entry in found.items() if entry["value"] is not None} == {
        statistic.name for statistic in CATALOGUE if statistic.status == VERIFIED
    }
    assert found["interceptions"] == {
        "value": None,
        "status": "inferred",
        "named": None,
        "events": 3,
    }
    assert found["passes_completed"]["value"] == found["passes_completed"]["named"] == 15


def test_totals_that_include_ai_teammates_are_not_credited_to_the_player():
    found = measured(with_events(passesmade="60", passattempts="70", goals="3", tacklesmade="9"))
    assert found["goals"] == {"value": None, "status": VERIFIED, "named": 3, "events": 2}
    assert found["passes_completed"]["value"] is None
    assert found["tackles_completed"]["value"] is None  # Nothing can separate the shares.
    assert found["assists"]["value"] == 1  # Both sources still agree.


def test_withheld_missing_and_absent_statistics_never_become_zero():
    withheld = measured(with_events("214:1,215:9,216:1", "", **dict.fromkeys(NAMED, "0")))
    assert all(entry["value"] is None for entry in withheld.values())
    assert withheld["assists"]["events"] == 0  # Both read zero, but EA zeroed the whole row.
    unreadable = measured(with_events("oops"))
    assert all(entry["value"] is None and entry["events"] is None for entry in unreadable.values())
    assert measured(with_events(goals=None))["goals"]["value"] is None
    assert measured(player(secondsPlayed="0")) == {}


def test_catalogue_is_consistent():
    names = [statistic.name for statistic in CATALOGUE]
    assert len(names) == len(set(names))
    for statistic in CATALOGUE:
        assert statistic.codes or statistic.named, statistic.name
        assert statistic.named or statistic.status != VERIFIED or statistic.codes


def test_diagnostic_tolerance_never_picks_a_winner_or_verifies_unrelated_counts():
    raw = with_events(passesmade="14", passattempts="22")
    found = measured(raw)
    assert found["passes_completed"]["value"] is None
    assert found["passes_attempted"]["value"] is None
    assert measured(with_events())["tackles_completed"]["value"] is None
    assert measured(with_events())["tackles_attempted"]["value"] is None
    assert found["shots"]["value"] == 4


def test_consistent_but_impossible_shooting_pair_is_disputed():
    found = measured(with_events(EVENTS.replace("214:2", "214:5"), goals="5"))
    assert found["goals"]["value"] is None
    assert found["shots"]["value"] is None
    assert found["assists"]["value"] == 1


def test_partial_zeroed_row_does_not_turn_missing_data_into_measured_zeros():
    raw = with_events("215:9", "", **dict.fromkeys(NAMED, "0"))
    del raw["tacklesmade"]
    assert all(s["value"] is None for s in measured(raw).values())
    assert all(
        s["value"] is None
        for s in measured(with_events("6:3", "", **dict.fromkeys(NAMED, "0"))).values()
    )
