"""The research scripts: synthetic scenarios and the read-only readiness report."""

import importlib.util
import json
import random
import sys
from datetime import UTC, datetime
from itertools import permutations
from pathlib import Path
from statistics import NormalDist, fmean
from uuid import uuid4

import pytest
from app.db.models import ClubSnapshot, Match
from app.judging.validation import _sides
from factories import CLUB_ID, OPPONENT_ID, match, player
from sqlalchemy import update
from test_judging import LEAGUE


def load(name: str):
    path = Path(__file__).parents[2] / "scripts" / f"{name}.py"
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


scenarios = load("methodology_scenarios")
seal = load("archive_seal")
evidence = load("evidence_readiness")


@pytest.fixture
def stored(engine, settings, tmp_path, monkeypatch):
    """The readiness report on every match stored at that moment, all admitted."""

    def report():
        path = tmp_path / f"{uuid4().hex}.json"
        seal.record(engine, settings, path)
        opened = json.loads(path.read_text(encoding="utf-8"))["opened"]
        monkeypatch.setattr(seal, "ADMITTED", seal.digest(opened))
        return evidence.report(engine, settings, path)

    return report


def test_a_leader_is_compared_with_every_rival_at_once():
    """Nine rivals at 9% each miss a pairwise cutoff of 10%, yet the leader is far from safe."""
    lead = 2**0.5 * NormalDist().inv_cdf(0.91)
    chance = scenarios.joint_best([lead] + [0.0] * 9, [1.0] * 10)
    assert chance[0] == pytest.approx(0.6411, abs=1e-3)
    assert sum(chance) == pytest.approx(1, abs=1e-3)


def test_candidates_who_differ_only_by_chance_have_no_leader():
    chance = scenarios.chances([0.1, 0.0, -0.1, 0.05], [10, 20, 30, 40])
    assert chance == [0.25] * 4


@pytest.mark.parametrize("spread", [0.0, 0.25, 0.5])
def test_short_records_gain_nothing_whatever_the_spread(spread):
    rng = random.Random(0)
    info = [20.0] * 5 + [40.0] * 5
    runs = 4000
    short = sum(
        scenarios.best(
            scenarios.balanced(
                scenarios.observe(rng, [rng.gauss(0.3, spread) for _ in info], info), info
            )
        )
        < 5
        for _ in range(runs)
    )
    assert short / runs == pytest.approx(0.5, abs=0.04)


def test_losing_the_weakest_records_is_undone_by_the_lost_record_test():
    rng = random.Random(0)
    values = sorted(rng.gauss(0, 1) for _ in range(200_000))
    seen = values[int(0.6 * len(values)) :]
    assert fmean(seen) - scenarios.selection(0.6) == pytest.approx(0, abs=0.02)
    assert scenarios.selection(0) == 0


def test_lost_records_of_a_yes_or_no_field_can_move_further_than_assumed():
    """The lost-record check is a sensitivity check. It does not bound the worst case."""
    share = 0.4  # Every "no" is lost, and only "yes" remains.
    actual = ((1 - (1 - share)) / (1 - share)) ** 0.5
    assert actual == pytest.approx(0.816, abs=1e-3)
    assert scenarios.selection(share) == pytest.approx(0.644, abs=1e-3)


APART = [2.0, 0.1, 0.0, -0.1, -0.2]
NEAR = [0.55, 0.5, 0.0, -0.4, -0.7]


@pytest.mark.parametrize(
    ("averages", "info", "moves", "expected"),
    [
        (APART, [30.0] * 5, None, "separated"),
        (NEAR, [30.0] * 5, None, "close, stable"),
        ([0.6, 0.55, 0.0, 0.0, 0.0, 0.0], [10.0, 40.0, *[20.0] * 4], None, "reversal"),
        ([0.6, 0.6, 0.0, 0.0, -0.6], [30.0] * 5, None, "exact tie"),
        ([0.01, 0.0, -0.01], [30.0] * 3, None, "not supported"),
        ([1.0], [30.0], None, "not supported"),
        # The leader's own losses, then a trailing player's, then both small ones together.
        (NEAR, [30.0] * 5, [0.2, 0, 0, 0, 0], "not supported"),
        (NEAR, [30.0] * 5, [0, 0.2, 0, 0, 0], "not supported"),
        (NEAR, [30.0] * 5, [0.03, 0.03, 0, 0, 0], "not supported"),
        (NEAR, [30.0] * 5, [0.03, 0, 0, 0, 0], "close, stable"),
        (APART, [30.0] * 5, [0.2, 0.2, 0.2, 0.2, 0.2], "separated"),
    ],
)
def test_outcomes_never_depend_on_the_order_of_candidates(averages, info, moves, expected):
    names = range(len(averages))
    results = set()
    for order in permutations(names):
        outcome, lead = scenarios.decide(
            [averages[i] for i in order],
            [info[i] for i in order],
            moves and [moves[i] for i in order],
        )
        results.add((outcome, frozenset(order[i] for i in lead)))
    assert [outcome for outcome, _ in results] == [expected]


def test_a_tie_is_never_settled_by_order():
    assert scenarios.leaders([1, 3, 3]) == [1, 2]
    with pytest.raises(ValueError, match="tie"):
        scenarios.best([1, 3, 3])


def test_equal_play_scores_higher_on_a_longer_record():
    """A property of the balanced score that the proposal must disclose."""
    scores = scenarios.balanced([0.6, 0.6] + [0.0] * 8, [10, 40] + [20] * 8)
    assert scores[:2] == pytest.approx([1.29, 2.04], abs=0.01)


@pytest.mark.parametrize("name", scenarios.SCENARIOS)
def test_every_scenario_runs_and_repeats(name, monkeypatch):
    monkeypatch.setattr(scenarios, "RUNS", 40)
    assert scenarios.run(name) == scenarios.run(name)


def test_reliability_separates_people_from_noise():
    alike = [(p, str(m), float(m)) for p in "abc" for m in range(4)]
    apart = [(p, str(m), float(ord(p))) for p in "abc" for m in range(4)]
    assert evidence.reliability(alike) == 0
    assert evidence.reliability(apart) == 1
    assert evidence.reliability(apart[:8]) is None  # Two people cannot show a spread.


SOUND = "214:1,217:2,218:2,215:{passes},216:5"
FIELDS = {"goals": "1", "assists": "0", "shots": "4"}


def row(name: str, passes: int, surplus: int = 0):
    return player(
        name,
        match_event_aggregate_0=SOUND.format(passes=passes),
        passesmade=str(passes + surplus),
        passattempts=str(passes + surplus + 5),
        **FIELDS,
    )


def appearances(number: int, squad: dict):
    stored = Match(
        ea_match_id=str(number),
        raw=match(number, players=squad),
        played_at=datetime(2026, 12, 1, tzinfo=UTC),
    )
    return [r for side in _sides(stored).values() for r in side]


def passing(rows, cohort="all_readable_rows"):
    return evidence.readiness(rows, CLUB_ID, 1)["reliability"]["passes_completed"][cohort]


def test_a_repeated_surplus_looks_like_skill_until_disputed_rows_are_removed():
    rng = random.Random(1)
    rows = []
    for number in range(1, 13):
        squad = {str(i): row(f"P{i}", rng.randint(8, 16)) for i in range(4)}
        squad["9"] = row("P9", rng.randint(8, 16), surplus=40)
        rows += appearances(number, squad)
    report = evidence.readiness(rows, CLUB_ID, 12)
    estimates = report["reliability"]["passes_completed"]
    assert estimates["all_readable_rows"]["estimate"] > 0.8
    assert estimates["reconciled_rows_only"]["estimate"] < 0.3
    assert estimates["reconciled_rows_only"]["people"] == 4
    assert report["lost_evidence"]["by_person"] == [[0, 12]] * 4 + [[12, 12]]
    # One opponent seen in all twelve matches is one person, not twelve.
    assert report["outside_players"]["forward"]["people"] == 1
    assert report["outside_players"]["forward"]["matches_for_planned_people"] == 107 * 12


def test_people_seen_once_are_readable_but_not_used():
    squad = {str(i): row(f"P{i}", 10 + i) for i in range(4)}
    rows = appearances(1, squad) + appearances(2, {k: squad[k] for k in "012"})
    found = passing(rows)
    assert (found["readable_rows"], found["readable_people"]) == (7, 4)
    assert (found["rows"], found["people"]) == (6, 3)


def test_replays_are_not_new_evidence_and_conflicts_need_resolution():
    single = [(p, "1", float(ord(p))) for p in "abc"]
    assert evidence.reliability(single * 2) is None
    with pytest.raises(ValueError, match="conflicting values"):
        evidence.reliability([*single, ("a", "1", 0.0)])
    squad = {str(i): row(f"P{i}", i + 5) for i in range(4)}
    rows = appearances(1, squad) + appearances(2, squad)
    assert evidence.readiness(rows + rows[:2] + rows, CLUB_ID, 2) == evidence.readiness(
        rows, CLUB_ID, 2
    )
    with pytest.raises(ValueError, match="conflicting rows"):
        evidence.readiness(rows + appearances(1, {"1": row("P1", 99)}), CLUB_ID, 2)


def test_zero_time_is_reported_separately_from_reliability(collector, stored, ea):
    ea.responses[LEAGUE][0]["players"][CLUB_ID]["501"]["secondsPlayed"] = "0"
    collector.run()
    report = stored()
    assert sum(report["lost_evidence"]["unrecorded_by_role"].values()) == 1
    assert sum(report["our_rows_by_role"].values()) == 3


def test_a_row_within_tolerance_is_not_counted_as_exact():
    found = passing(appearances(1, {"1": row("P1", 10, surplus=1)}), "reconciled_rows_only")
    assert (found["readable_rows"], found["exact_rows"]) == (1, 0)


@pytest.mark.parametrize(
    ("rating", "state"),
    [("NaN", "invalid"), ("999", "invalid"), (True, "invalid"), (None, "missing"), ("0", None)],
)
def test_unusable_ratings_are_counted_and_never_used(rating, state):
    rows = appearances(1, {"1": row("P1", 10) | {"rating": rating}})
    found = evidence.readiness(rows, CLUB_ID, 1)["reliability"]["ea_rating"]["all_readable_rows"]
    assert found["readable_rows"] == (state is None)
    assert (found["missing"], found["invalid"]) == (state == "missing", state == "invalid")
    assert found["exact_rows"] is None  # EA has no second source for its rating.


def test_removing_a_match_can_also_move_the_role_norm():
    squads = [{str(i): row(f"P{i}", 10 + i) for i in range(4)} for _ in range(3)]
    squads[2] = {str(i): row(f"P{i}", 40 - 9 * i) for i in range(4)}
    rows = [r for number, squad in enumerate(squads, 1) for r in appearances(number, squad)]
    ranges = passing(rows)["without_one_match"]
    # The remaining matches are identical, so both agree people differ perfectly there.
    assert ranges["fixed_norms"][1] == ranges["refitted_norms"][1] == 1
    assert passing(rows)["estimate"] < 0.5


def test_a_controller_who_plays_less_with_their_own_pro_shows():
    """The likely controller has the largest surplus. A small difference is not a surplus."""
    rows = []
    for number in range(1, 5):
        squad = {"1": row("P1", 10, surplus=40), "2": row("P2", 20), "3": row("P3", 20, surplus=1)}
        rows += appearances(number, squad)
    found = evidence.own_pro_opportunity(rows, CLUB_ID)
    assert found == {
        "matches": 4,
        "without_a_pass": 0,
        "left_out": {},
        "ratio": 0.5,
        "without_one_match": [0.5, 0.5],
    }
    nobody = [r for r in rows if r.player_id != "1"]
    found = evidence.own_pro_opportunity(nobody, CLUB_ID)
    assert (found["matches"], found["left_out"]) == (0, {"nobody_with_a_surplus": 4})


def test_a_tied_surplus_decides_nothing_and_a_true_zero_counts():
    """Review of version 3. A tie went to whoever passed more, and a zero dropped the match."""

    def found(*people):
        rows = []
        for number in range(1, 5):
            squad = {str(i): row(f"P{i}", n, surplus=s) for i, (n, s) in enumerate(people, 1)}
            rows += appearances(number, squad)
        return evidence.own_pro_opportunity(rows, CLUB_ID)

    tied = found((2, 12), (20, 12), (10, 0))
    assert (tied["matches"], tied["ratio"], tied["left_out"]) == (0, None, {"tied_surplus": 4})
    zero = found((0, 12), (10, 0))
    assert (zero["matches"], zero["without_a_pass"], zero["ratio"]) == (4, 4, 0.0)


def test_possession_codes_are_compared_across_sides_and_can_be_unknown():
    rows = []
    for number, lost in enumerate((3, 6, 9), 1):
        squads = match(
            number,
            players={"1": player("P1", match_event_aggregate_0=f"105:{lost},216:4,108:1")},
        )
        ours, theirs = squads["players"][CLUB_ID], squads["players"][OPPONENT_ID]
        theirs.update(
            {k: v | {"match_event_aggregate_0": f"108:{lost},105:1"} for k, v in ours.items()}
        )
        stored = Match(
            ea_match_id=str(number), raw=squads, played_at=datetime(2026, 12, 1, tzinfo=UTC)
        )
        rows += [r for side in _sides(stored).values() for r in side]
    found = evidence.possession_codes(rows)
    assert found["lost_by_a_side_and_won_by_the_other"]["pairs"] == 6
    assert found["lost_by_a_side_and_won_by_the_other"]["correlation"] > 0.8
    assert evidence.possession_codes(rows[:1])["lost_and_failed_passes_by_a_player"] == {
        "pairs": 1,
        "correlation": None,
    }


def test_a_reference_counts_matches_and_not_the_people_in_them():
    """Two people doing the same in one match say no more about a role than one of them."""
    alone = [(str(m), 1.0, count) for m, count in enumerate((8, 10, 12, 14))]
    found = evidence.reference(alone)
    assert (found["expected"], found["spread"]) == (11, pytest.approx(5**0.5))
    assert (found["matches"], found["error"]) == (4, pytest.approx((20 / 3 / 4) ** 0.5 / 5**0.5))
    assert evidence.reference(alone * 2) == pytest.approx(found)
    # Half a match with half the count is the same rate.
    assert evidence.reference([(m, s / 2, c / 2) for m, s, c in alone]) == pytest.approx(found)
    assert evidence.reference(alone[:2] * 5) is None
    # Worked out by hand in the independent review, with unequal time and two people in a match.
    mixed = [("A", 1, 2), ("A", 0.5, 2), ("B", 0.25, 2), ("C", 1, 1), ("D", 0.75, 3)]
    assert evidence.reference(mixed)["error"] == pytest.approx((80 / 441) ** 0.5)


def test_references_come_from_opponents_only():
    def references(own_passes):
        rows = []
        for number in range(1, 5):
            stored = match(number, players={"1": row("P1", own_passes)})
            stored["players"][OPPONENT_ID] = {"2": row("P2", 10 + number, surplus=30)}
            found = Match(ea_match_id=str(number), raw=stored, played_at=datetime.now(UTC))
            rows += [r for side in _sides(found).values() for r in side]
        report = evidence.readiness(rows, CLUB_ID, 4)
        return report["role_references"], report["source_differences"]["passes_completed"]

    found, differences = references(10)
    assert references(50)[0] == found
    passes = found["forward"]["statistics"]["passes_completed"]
    assert (passes["events"]["expected"], passes["named"]["expected"]) == (12.5, 42.5)
    same = {"unreadable": 0, "rows": 4, "scaled_rows": 4}
    assert differences["ordinary"] == same | {"differ": 0, "scaled_size": 0.0}
    assert differences["surplus"] == same | {"differ": 4, "scaled_size": 26.83}


def test_a_source_difference_shows_without_a_spread():
    rows = appearances(1, {"1": row("P1", 10) | {"goals": "3"}})
    goals = evidence.source_differences(rows, {})["goals"]["ordinary"]
    assert (goals["rows"], goals["differ"]) == (1, 1)
    assert (goals["scaled_rows"], goals["scaled_size"]) == (0, None)


def test_the_stored_report_repeats_and_names_nobody(collector, stored):
    collector.run()
    first = json.dumps(stored(), default=str)
    assert first == json.dumps(stored(), default=str)
    report = json.loads(first)
    assert report["matches"] == report["continuity"]["all_history"]["matches"]["leagueMatch"] == 2
    assert report["continuity"]["season_games_reported"] == 40
    for fingerprint in (
        report["input_fingerprint"],
        report["manifest"]["statistics_catalogue"],
        report["manifest"]["tool_version"],
    ):
        first = first.replace(fingerprint, "")
    for private in ("Player1", "Rival1", "Example FC", "501", CLUB_ID, OPPONENT_ID, "9000001"):
        assert private not in first


def test_the_fingerprint_covers_the_season_counter(collector, engine, stored):
    collector.run()
    before = stored()
    with engine.begin() as connection:
        connection.execute(
            update(ClubSnapshot)
            .where(ClubSnapshot.source_endpoint == "currentSeasonLeaderboard/search")
            .values(games_played=41)
        )
    after = stored()
    assert after["continuity"]["season_games_reported"] == 41
    assert after["input_fingerprint"] != before["input_fingerprint"]


def test_a_rating_the_collector_refused_cannot_break_the_report(collector, stored, ea):
    for raw in ea.responses[LEAGUE]:
        raw["players"][CLUB_ID]["501"]["rating"] = "NaN"
    collector.run()
    found = stored()["reliability"]["ea_rating"]["all_readable_rows"]
    assert (found["readable_rows"], found["invalid"]) == (2, 2)
