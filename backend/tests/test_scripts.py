"""The research scripts: synthetic scenarios and the read-only readiness report."""

import importlib.util
import json
import random
import sys
from datetime import UTC, datetime
from pathlib import Path
from statistics import NormalDist, fmean

import pytest
from app.db.models import Match
from app.judging.validation import _sides
from factories import CLUB_ID, OPPONENT_ID, match, player


def load(name: str):
    path = Path(__file__).parents[2] / "scripts" / f"{name}.py"
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


scenarios = load("methodology_scenarios")
evidence = load("evidence_readiness")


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


def test_a_repeated_surplus_looks_like_skill_until_disputed_rows_are_removed():
    rng = random.Random(1)
    rows = []
    for number in range(1, 13):
        squad = {str(i): row(f"P{i}", rng.randint(8, 16)) for i in range(4)}
        squad["9"] = row("P9", rng.randint(8, 16), surplus=40)
        stored = Match(
            ea_match_id=str(number),
            raw=match(number, players=squad),
            played_at=datetime(2026, 12, 1, tzinfo=UTC),
        )
        rows += [r for side in _sides(stored).values() for r in side]
    report = evidence.readiness(rows, CLUB_ID, 12)
    passing = report["reliability"]["passes_completed"]
    assert passing["all_readable_rows"]["estimate"] > 0.8
    assert passing["reconciled_rows_only"]["estimate"] < 0.3
    assert passing["reconciled_rows_only"]["people"] == 4
    assert report["lost_evidence"]["by_person"] == [[0, 12]] * 4 + [[12, 12]]
    # One opponent seen in all twelve matches is one person, not twelve.
    assert report["outside_players"]["forward"]["people"] == 1
    assert report["outside_players"]["forward"]["matches_for_planned_people"] == 107 * 12


def test_the_stored_report_repeats_and_names_nobody(collector, engine, settings):
    collector.run()
    first = json.dumps(evidence.report(engine, settings), default=str)
    assert first == json.dumps(evidence.report(engine, settings), default=str)
    report = json.loads(first)
    assert report["matches"] == report["continuity"]["league_matches_stored"] == 2
    assert report["continuity"]["season_games_reported"] == 40
    for private in ("Player1", "Rival1", "Example FC", "501", CLUB_ID, OPPONENT_ID, "9000001"):
        assert private not in first.replace(report["input_fingerprint"], "").replace(
            report["statistics_catalogue"], ""
        )
