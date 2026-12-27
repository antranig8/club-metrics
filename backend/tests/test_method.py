"""The synthetic judging procedure. Each test pins an approved decision or a safeguard."""

import ast
import random
from pathlib import Path

import pytest
from app.judging import method
from app.judging.method import Appearance, Reading, Rules, resolve
from test_scripts import load

EVEN = {"weight": 1, "expected": 10, "spread": 2, "error": 0}
RULES = {
    "name": "test",
    "status": "experimental",
    "roles": {
        "forward": {
            "chances": EVEN | {"family": "creation"},
            "shots": EVEN | {"family": "shooting"},
        },
        "defender": {
            "regains": EVEN | {"family": "regains"},
            "errors": EVEN | {"family": "errors", "weight": -1},
        },
    },
    "match_cap": 3,
    "slump_length": 4,
    "slump_below": -0.5,
    "slump_weight": 0.5,
    "decisive_weight": 2,
    "context_limit": 0.3,
    "cover_limit": 0.1,
    "achievement_limit": 0.1,
    "shared_limit": 0.4,
    "gap_low": -2,
    "gap_high": 2,
    "wrong_leader_risk": 0.1,
}


def rules(**changes) -> Rules:
    return Rules.model_validate(RULES | changes)


def played(player: str, n: int, level: float, role: str = "forward", **changes) -> Appearance:
    """One full, ordinary match at `level` spreads above what the role expects."""
    share = changes.get("share", 1.0)
    signs = {name: 1 if c["weight"] > 0 else -1 for name, c in RULES["roles"][role].items()}
    readings = {
        name: Reading(state="measured", value=(10 + 2 * level * sign) * (share or 1))
        for name, sign in signs.items()
    }
    facts = {
        "player": f"synthetic-{player}",
        "match": f"synthetic-{n}",
        "session": f"synthetic-s{n // 2}",
        "order": n,
        "role": role,
        "share": share,
        "readings": readings,
        "importance": 0.0,
        "recorded_before_kickoff": True,
    }
    return Appearance.model_validate(facts | changes)


def season(player: str, levels, role: str = "forward", **changes) -> list[Appearance]:
    return [played(player, n, level, role, **changes) for n, level in enumerate(levels)]


def noisy(player: str, level: float, matches: int, seed: int, role="forward") -> list[Appearance]:
    rng = random.Random(seed)
    return season(player, [level + rng.gauss(0, 0.5) for _ in range(matches)], role)


def merit(appearances, chosen=None) -> float:
    decision = resolve(appearances, chosen or rules(), [])
    (found,) = decision.players.values()
    return found.merit


CLEAR = noisy("a", 1.5, 20, 1) + noisy("b", 0, 20, 2) + noisy("c", -0.2, 20, 3)


# Boundaries.


def test_every_open_number_must_be_supplied_and_none_can_be_approved():
    for name in Rules.model_fields:
        assert Rules.model_fields[name].is_required()
        with pytest.raises(ValueError, match=name):
            Rules.model_validate({k: v for k, v in RULES.items() if k != name})
    with pytest.raises(ValueError, match="status"):
        rules(status="approved")


def test_real_identifiers_are_refused():
    facts = played("a", 1, 0).model_dump()
    for field in ("player", "match", "session"):
        with pytest.raises(ValueError, match=field):
            Appearance.model_validate(facts | {field: "286000000000000"})


def test_the_method_reaches_no_evidence_store_and_nothing_uses_it():
    app = Path(method.__file__).parents[1]
    tree = ast.parse(Path(method.__file__).read_text(encoding="utf-8"))
    imported = {n.module or "" for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
    imported |= {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
    assert not [name for name in imported if name.startswith(("app", "sqlalchemy", "httpx"))]
    for path in app.rglob("*.py"):
        if path != Path(method.__file__):
            assert "judging.method" not in path.read_text(encoding="utf-8")
            assert "import method" not in path.read_text(encoding="utf-8")


def test_a_clear_leader_is_reported_and_never_named_a_winner():
    decision = resolve(CLEAR, rules(), [])
    assert (decision.outcome, decision.leaders) == ("separated", ("synthetic-a",))
    assert "names no award winner" in decision.notice


# Decisions 1, 3 and 4: merit, consistency and volume.


def test_merit_ignores_volume_while_certainty_does_not():
    short, long = (
        resolve(noisy("a", 0, 6, 5) + season("b", [1.0, 0.0] * n), rules(), []).players[
            "synthetic-b"
        ]
        for n in (3, 12)
    )
    assert short.merit == pytest.approx(long.merit)
    assert short.error > long.error


def test_one_good_match_can_lead_without_looking_certain():
    decision = resolve([*CLEAR, played("d", 0, 2.9)], rules(), [])
    assert decision.leaders == ("synthetic-d",)
    assert decision.outcome == "close, stable"
    assert "synthetic-a" in decision.rivals


def test_a_long_slump_shows_and_an_occasional_poor_match_or_a_break_does_not():
    slump = [-1.0] * 8 + [1.0] * 8
    scattered = [-1.0, 1.0] * 8
    steady = [0.0] * 16
    assert merit(season("a", slump)) < merit(season("a", scattered)) - 0.1
    assert merit(season("a", scattered)) == pytest.approx(merit(season("a", steady)))
    with_break = [a.model_copy(update={"order": a.order * 50}) for a in season("a", slump)]
    assert merit(with_break) == merit(season("a", slump))


# Decisions 2 and 6: role and time actually played.


def test_equal_play_is_equal_in_every_role_and_for_any_time_played():
    full = merit(season("a", [0.8] * 6))
    assert merit(season("a", [0.8] * 6, "defender")) == pytest.approx(full)
    assert merit(season("a", [0.8] * 6, share=0.4)) == pytest.approx(full)


def test_mistakes_lower_merit():
    tidy, sloppy = (
        played("a", 1, 0, "defender").model_copy(
            update={
                "readings": {
                    "regains": Reading(state="measured", value=10),
                    "errors": Reading(state="measured", value=count),
                }
            }
        )
        for count in (6, 14)
    )
    assert merit([tidy]) > 0 > merit([sloppy])


# Decision 5: gaps.


def test_only_a_measured_reading_can_hold_a_value():
    for state in ("missing", "invalid", "disputed", "not_applicable"):
        with pytest.raises(ValueError, match="measured"):
            Reading(state=state, value=0)
    with pytest.raises(ValueError, match="measured"):
        Reading(state="measured")


@pytest.mark.parametrize("state", ["missing", "invalid", "disputed", None])
def test_an_unreadable_count_is_a_gap_and_never_a_zero(state):
    own = season("a", [0.5] * 6)
    readings = dict(own[0].readings)
    del readings["shots"]
    if state:
        readings["shots"] = Reading(state=state)
    gap = [own[0].model_copy(update={"readings": readings}), *own[1:]]
    zero = readings | {"shots": Reading(state="measured", value=0)}
    zeroed = [own[0].model_copy(update={"readings": zero}), *own[1:]]
    assert merit(gap) == pytest.approx(merit(own)) and merit(zeroed) < merit(own)
    found = resolve(gap, rules(), []).players["synthetic-a"]
    assert found.low < found.merit < found.high
    assert found.gaps == {"component unreadable": 1}
    assert resolve(zeroed, rules(), []).players["synthetic-a"].states["true zero"] == 1


def test_playing_as_usual_is_always_plausible():
    """Someone far better, or worse, than the plausible values must stay inside their own range."""
    for level in (2.1, -2.1):
        own = season("a", [level] * 6)
        own[0] = own[0].model_copy(update={"share": None, "readings": {}})
        found = resolve(own, rules(gap_low=-0.5, gap_high=0.5), []).players["synthetic-a"]
        assert found.low <= found.merit <= found.high and found.low < found.high


def test_gaps_defer_only_when_they_could_change_the_leader():
    lost = {"share": None, "readings": {}}
    one = [*CLEAR[:-1], CLEAR[-1].model_copy(update=lost)]
    assert resolve(one, rules(), []).outcome == "separated"
    many = [a.model_copy(update=lost) if a.order < 14 else a for a in CLEAR]
    decision = resolve(many, rules(), [])
    assert (decision.outcome, decision.rivals) == (
        "not supported",
        ("synthetic-b", "synthetic-c"),
    )


def test_gaps_and_chance_are_tested_together():
    """The lead survives the gaps and exceeds chance, but does not exceed chance with the gaps."""
    pair = noisy("a", 0.5, 20, 1) + noisy("b", 0, 20, 2)
    lost = {"share": None, "readings": {}}
    gaps = [a.model_copy(update=lost) if a.order in (3, 9) else a for a in pair]
    assert resolve(pair, rules(), []).outcome == "separated"
    decision = resolve(gaps, rules(), [])
    leader, rival = decision.players.values()
    assert leader.low > rival.high
    assert leader.merit - rival.merit > 2 * (leader.error**2 + rival.error**2) ** 0.5
    assert decision.outcome == "close, stable"


def test_visible_loss_range_includes_the_original_merit_in_this_fixture():
    """Decision 5. This checks a merit interval, not the chance of a new separation."""
    rng = random.Random(4)
    own = season("a", [rng.gauss(0, 1) for _ in range(12)])
    truth = merit(own)
    worst = sorted(own, key=lambda a: a.readings["shots"].value)[:4]
    hidden = [
        a.model_copy(update={"share": None, "readings": {}}) if a in worst else a for a in own
    ]
    found = resolve(hidden, rules(), []).players["synthetic-a"]
    assert found.low <= truth <= found.high < merit(own) + 4


def test_an_unknown_role_stays_unknown_and_an_unjudged_one_blocks():
    for role, gap in ((None, "role unknown"), ("goalkeeper", "role cannot be judged")):
        keeper = [a.model_copy(update={"role": role}) for a in noisy("d", 0, 8, 6)]
        decision = resolve(CLEAR + keeper, rules(), [])
        assert decision.players["synthetic-d"].merit is None
        assert decision.players["synthetic-d"].gaps[gap] == 8
        assert (decision.outcome, decision.rivals) == ("not supported", ("synthetic-d",))


# Decision 11: work through other characters.


def test_work_through_any_changes_nothing_and_is_kept():
    plain = resolve(CLEAR, rules(), [])
    busy = [
        a.model_copy(update={"other_characters": {"shots": 9.0, "errors": 5.0}})
        if a.player == "synthetic-b"
        else a
        for a in CLEAR
    ]
    decision = resolve(busy, rules(), [])
    assert decision.outcome == plain.outcome
    for player, before in plain.players.items():
        after = decision.players[player]
        assert (after.merit, after.low, after.high, after.error) == (
            before.merit,
            before.low,
            before.high,
            before.error,
        )
    assert decision.players["synthetic-b"].other_characters == {"shots": 180.0, "errors": 100.0}


# Decisions 7 and 8: context, cover and achievement.


def test_context_is_symmetric_limited_and_must_be_recorded_first():
    chosen = rules(slump_weight=0, context_limit=0.3)

    def swing(level, **changes):
        base = season("a", [0.0] * 5)
        return merit([*base, played("a", 9, level, importance=1.0, **changes)], chosen) - merit(
            [*base, played("a", 9, level)], chosen
        )

    assert swing(1.0) == pytest.approx(-swing(-1.0)) and swing(1.0) > 0
    assert swing(1.0, recorded_before_kickoff=False) == 0
    # The match counts as 3, the cap, so the plain average is 0.5. Weight 50 can add only 0.3.
    heroic = [*season("a", [0.0] * 5), played("a", 9, 3.0, importance=1.0)]
    assert merit(heroic, rules(decisive_weight=50)) == pytest.approx(0.8)


def test_unrecorded_stakes_widen_the_range_whichever_way_the_match_went():
    base = season("a", [0.0] * 5)
    good, poor = (
        resolve([*base, played("a", 9, level, importance=None)], rules(), []).players["synthetic-a"]
        for level in (1.0, -1.0)
    )
    assert good.low == good.merit < good.high
    assert poor.low < poor.merit == poor.high
    assert good.gaps == {"stakes unknown": 1}


def test_the_range_holds_every_way_of_filling_the_gaps():
    """Brute force over roles, counts, time, stakes and claims. The ends must contain them all."""
    rng = random.Random(8)
    chosen = rules(match_cap=2, slump_length=2, shared_limit=0.35)
    for _ in range(150):
        known = season(
            "a", [rng.gauss(0, 1) for _ in range(5)], rng.choice(["forward", "defender"])
        )
        gaps = {
            0: {"readings": {}},
            1: {"role": None, "readings": {}},
            2: {"recorded_before_kickoff": False},
            3: cover(3, None, "achievement"),
        }
        hidden = [Appearance.model_validate(a.model_dump() | gaps.get(a.order, {})) for a in known]
        found = resolve(hidden, chosen, []).players["synthetic-a"]
        assert found.low <= found.merit <= found.high
        for _ in range(20):
            level = {n: rng.uniform(-2, 2) for n in (0, 1)}
            filled = [
                played("a", 0, level[0], known[0].role),
                played("a", 1, level[1], rng.choice(["forward", "defender"])),
                known[2].model_copy(update={"importance": rng.random()}),
                played(
                    "a", 3, 0, known[3].role, **cover(3, rng.random(), "achievement")
                ).model_copy(update={"readings": known[3].readings}),
                known[4],
            ]
            assert found.low - 1e-9 <= merit(filled, chosen) <= found.high + 1e-9


def test_a_wrong_norm_matters_between_roles_and_cancels_within_one():
    wrong = {
        role: {name: c | {"error": 1.5} for name, c in components.items()}
        for role, components in RULES["roles"].items()
    }
    ahead = noisy("a", 1.0, 20, 1)
    for role, outcome in (("forward", "separated"), ("defender", "close, stable")):
        pair = ahead + noisy("b", 0, 20, 2, role)
        assert resolve(pair, rules(), []).outcome == "separated"
        assert resolve(pair, rules(roles=wrong), []).outcome == outcome


def cover(n: int, quality, kind="cover"):
    return {"extras": [{"kind": kind, "action": f"{kind} {n}", "quality": quality}]}


def test_cover_and_achievement_are_bounded_and_more_occasions_earn_nothing():
    base = season("a", [0.0] * 6)
    once = [played("a", 0, 0.0, **cover(0, 1.0)), *base[1:]]
    often = [played("a", n, 0.0, **cover(n, 1.0)) for n in range(6)]
    assert merit(once) - merit(base) == pytest.approx(0.1)
    assert merit(often) == pytest.approx(merit(once))
    unproven = resolve([played("a", 0, 0.0, **cover(0, None)), *base[1:]], rules(), [])
    found = unproven.players["synthetic-a"]
    assert found.merit == pytest.approx(merit(base)) and found.high > found.merit


def test_everything_in_one_match_stays_inside_the_shared_limit():
    extras = cover(0, 1.0)["extras"] + cover(0, 1.0, "achievement")["extras"]
    heroic = played("a", 9, 3.0, importance=1.0, extras=extras)
    chosen = rules(shared_limit=0.2, decisive_weight=9)
    found = resolve([*season("a", [0.0] * 5), heroic], chosen, []).players["synthetic-a"]
    assert found.merit - found.parts["performance"] == pytest.approx(0.2)


def test_one_action_is_never_credited_twice():
    twice = [
        {"kind": kind, "action": "the same run", "quality": 1.0}
        for kind in ("cover", "achievement")
    ]
    with pytest.raises(ValueError, match="credited twice"):
        merit([played("a", 0, 0.0, extras=twice)])
    roles = {"forward": {n: EVEN | {"family": "shooting"} for n in ("shots", "on target")}}
    with pytest.raises(ValueError, match="one from each family"):
        rules(roles=roles)
    own = played("a", 0, 0.5)
    more = own.model_copy(
        update={"readings": own.readings | {"rating": Reading(state="measured", value=9.9)}}
    )
    assert merit([more]) == merit([own])
    assert resolve([more], rules(), []).players["synthetic-a"].uncredited == {"rating": 1}


# Repeats, corrections, names and order.


def test_replays_corrections_order_and_names():
    plain = resolve(CLEAR, rules(), [])
    shuffled = CLEAR * 3
    random.Random(1).shuffle(shuffled)
    assert resolve(shuffled, rules(), []) == plain
    fixed = CLEAR[0].model_copy(update={"revision": 1, "readings": CLEAR[20].readings})
    expected = merit([fixed.model_copy(update={"revision": 0}), *CLEAR[1:20]])
    for evidence in ([fixed, *CLEAR], [*CLEAR, fixed]):
        corrected = resolve(evidence, rules(), [])
        assert corrected.superseded == 1
        assert corrected.players["synthetic-a"].appearances == 20
        assert corrected.players["synthetic-a"].merit == expected != merit(CLEAR[:20])
    with pytest.raises(ValueError, match="two versions"):
        resolve([*CLEAR, fixed.model_copy(update={"revision": 0})], rules(), [])
    swap = {"synthetic-a": "synthetic-z", "synthetic-b": "synthetic-a"}
    renamed = [a.model_copy(update={"player": swap.get(a.player, a.player)}) for a in CLEAR]
    found = resolve(renamed, rules(), [])
    assert (found.outcome, found.leaders) == (plain.outcome, ("synthetic-z",))
    assert found.players["synthetic-z"] == plain.players["synthetic-a"]


# Decision 9 and the outcomes.


def test_outcomes_that_defer():
    assert resolve(season("a", [1.0] * 4), rules(), []).outcome == "not supported"
    single = [played(p, 0, level) for p, level in (("a", 1.0), ("b", 0.0))]
    assert "two sessions" in resolve(single, rules(), []).reason
    pair = noisy("a", 0.6, 12, 1)
    twin = [a.model_copy(update={"player": "synthetic-b"}) for a in pair]
    third = noisy("c", -2, 12, 9)
    tie = resolve(pair + twin + third, rules(), [])
    assert (tie.outcome, tie.leaders) == ("exact tie", ("synthetic-a", "synthetic-b"))


def test_an_alternative_can_only_cast_doubt():
    steady, streaky = season("a", [0.5] * 12), season("b", [-1.0] * 6 + [2.2] * 6)
    rest = noisy("c", -2, 12, 7)
    capped = rules(match_cap=1, name="low cap")
    decision = resolve(steady + streaky + rest, rules(slump_weight=0), [capped])
    assert (decision.outcome, decision.leaders) == ("reversal", ("synthetic-b",))
    assert decision.alternatives == {"1: low cap": ("synthetic-a",)}
    assert decision.rivals == ("synthetic-a",)


# The experiments in scripts/synthetic_method.py.

experiments = load("synthetic_method")


def test_two_equal_leaders_are_rarely_separated_by_chance(monkeypatch):
    """Smoke test for one scenario. This does not establish calibration."""
    monkeypatch.setattr(experiments, "RUNS", 300)
    level = experiments.TOP_TWO
    found = experiments.simulate(
        lambda rng: (experiments.squad(rng, level, 8), level),
        experiments.rules(wrong_leader_risk=0.2),
    )
    assert 0.1 < found["separated"] < 0.2 + 3 * (0.2 * 0.8 / 300) ** 0.5


def test_every_experiment_runs(monkeypatch):
    monkeypatch.setattr(experiments, "RUNS", 2)
    for name, experiment in experiments.EXPERIMENTS.items():
        title, columns, rows = experiment()
        assert title.startswith(name)
        for row in (rows[0], rows[-1]):
            cells = row()
            assert len(cells) == len(columns)
            assert all(isinstance(cell, str | float) for cell in cells)


def test_resolve_rechecks_copies_constructed_objects_and_nested_readings():
    for field in ("player", "match", "session"):
        with pytest.raises(ValueError, match=field):
            resolve([CLEAR[0].model_copy(update={field: "123"})], rules(), [])
    bad = rules().model_copy(update={"status": "approved"})
    with pytest.raises(ValueError, match="status"):
        resolve(CLEAR, bad, [])
    with pytest.raises(ValueError, match="status"):
        resolve(CLEAR, rules(), [bad])
    own = played("a", 1, 0)
    own.readings["shots"] = Reading.model_construct(state="disputed", value=99)
    with pytest.raises(ValueError, match="measured"):
        resolve([own], rules(), [])


def test_contradictory_match_facts_and_action_reuse_are_refused():
    with pytest.raises(ValueError, match="order"):
        resolve([CLEAR[0], played("a", 8, 1, order=0)], rules(), [])
    with pytest.raises(ValueError, match="stakes"):
        resolve([CLEAR[0], played("b", 0, 1, importance=1.0)], rules(), [])
    extra = {"kind": "cover", "action": "shots", "quality": 1}
    with pytest.raises(ValueError, match="credited twice"):
        resolve([played("a", 0, 1, extras=[extra])], rules(), [])


def test_no_variation_does_not_establish_certainty_for_a_guest():
    fixed = season("a", [0.7] * 6)
    decision = resolve([*fixed, played("b", 0, 2)], rules(), [])
    assert decision.outcome == "not supported"
    assert decision.players["synthetic-b"].error is None


def test_a_fully_unreadable_contender_cannot_drop_out_of_the_chance_test():
    guest = played("d", 0, 0, share=None, readings={})
    decision = resolve([*CLEAR, guest], rules(gap_low=-0.1, gap_high=0.1), [])
    assert decision.players["synthetic-d"].high < decision.players["synthetic-a"].low
    assert decision.outcome == "not supported"
    assert decision.rivals == ("synthetic-d",)


def test_a_tie_that_depends_on_missing_values_is_unsupported():
    pair = noisy("a", 1, 8, 4) + noisy("b", 1, 8, 4)
    gap = played("b", 9, 0, share=None, readings={})
    decision = resolve([*pair, gap, *noisy("c", -1, 12, 8)], rules(), [])
    assert len(decision.leaders) == 2
    assert decision.outcome == "not supported"


def test_an_alternative_without_support_or_separation_cannot_confirm_a_leader():
    missing = rules(roles={"defender": RULES["roles"]["defender"]})
    assert resolve(CLEAR, rules(), [missing]).outcome == "not supported"
    pair = noisy("a", 0.5, 20, 1) + noisy("b", 0, 20, 2)
    strict = rules(wrong_leader_risk=0.00001)
    assert resolve(pair, rules(), []).outcome == "separated"
    assert resolve(pair, rules(), [strict]).outcome == "close, stable"
    assert resolve(pair, strict, [rules()]).outcome == "close, stable"


def test_an_unproven_extra_can_dilute_an_existing_average():
    known = played("a", 0, 1, **cover(0, 1.0))
    claim = played("a", 1, 1, **cover(1, None))
    found = resolve([known, claim], rules(), []).players["synthetic-a"]
    assert found.low == merit([known, played("a", 1, 1, **cover(1, 0.0))])
    assert found.low < found.merit == found.high


def test_lost_denominators_with_measured_counts_allow_short_exposures():
    base = season("a", [0.0] * 4)
    lost = played("a", 5, 0, share=None)
    chosen = rules(gap_low=-0.1, gap_high=0.1)
    found = resolve([*base, lost], chosen, []).players["synthetic-a"]
    short = lost.model_copy(update={"share": 0.5})
    assert found.high >= merit([*base, short], chosen) > found.merit


def test_multiple_lost_durations_vary_independently_with_role_and_context():
    base = season("a", [1.3] * 4)
    chosen = rules(gap_low=-0.5, gap_high=0.5, decisive_weight=5)
    hidden = [played("a", n, 0, share=None, readings={}, importance=None) for n in (4, 5)]
    found = resolve(base + hidden, chosen, []).players["synthetic-a"]
    for t in (0.01, 0.6, 1.0):
        for u in (0.01, 0.6, 1.0):
            for level in (-0.5, 0.5):
                filled = [
                    played("a", 4, level, share=t, importance=1.0),
                    played("a", 5, level, "defender", share=u),
                ]
                value = merit(base + filled, chosen)
                assert found.low - 1e-12 <= value <= found.high + 1e-12


def test_simulated_ties_do_not_count_as_leads_by_name(monkeypatch):
    monkeypatch.setattr(experiments, "RUNS", 1)
    equal = noisy("0", 1, 8, 4) + noisy("1", 1, 8, 4)
    s = experiments.simulate(lambda rng: (equal, [1, 1]), rules())
    assert s["leads"] == s["short"] == 0
    s = experiments.simulate(lambda rng: ([], []), rules())
    assert s["not supported"] == 1


def test_weakest_matches_use_the_role_weights_and_cap():
    def game(finish, passing):
        counts = {"creation": 10, "finishing": finish, "passing": passing}
        readings = {n: Reading(state="measured", value=v) for n, v in counts.items()}
        return played("a", 0, 0, readings=readings)

    chosen = experiments.rules()
    assert experiments.result(game(5, 18), chosen) < experiments.result(game(10, 10), chosen)
    assert experiments.result(game(100, 10), chosen) == chosen.match_cap


def test_guests_leave_regulars_unchanged(monkeypatch):
    observed = []

    def capture(trial, chosen):
        evidence, _ = trial(random.Random(1))
        observed.append(evidence[:400])
        return dict.fromkeys(("close, stable", "separated", "right", "guest"), 0)

    monkeypatch.setattr(experiments, "simulate", capture)
    for row in experiments.thin_records()[2]:
        row()
    assert len(observed[0]) == 400
    assert all(players == observed[0] for players in observed)


def test_reproduction_preserves_the_inputs_and_distinguishes_rules_from_research():
    chosen = rules()
    original = [a.model_dump() for a in CLEAR]
    plain = resolve(CLEAR, chosen, [])
    repeated = resolve(
        (Appearance.model_validate_json(a.model_dump_json()) for a in reversed(CLEAR)),
        Rules.model_validate_json(chosen.model_dump_json()),
        [],
    )
    assert repeated == plain
    assert [a.model_dump() for a in CLEAR] == original
    assert plain.method_version == method.METHOD_VERSION
    varied = resolve(CLEAR, chosen, [rules(match_cap=2)])
    assert varied.input_fingerprint == plain.input_fingerprint
    assert varied.rules_fingerprint != plain.rules_fingerprint
    tagged = CLEAR[0].model_copy(update={"other_characters": {"mistakes": 3}})
    busy = resolve([tagged, *CLEAR[1:]], chosen, [])
    assert busy.rules_fingerprint == plain.rules_fingerprint
    assert busy.input_fingerprint != plain.input_fingerprint
    assert busy.outcome == plain.outcome


def test_balanced_session_error_matches_an_independent_calculation():
    # Four matches per player, two per session. Within-session sums of squares
    # are 4 per player. Session means are -1 and +1 relative to each person's mean.
    from math import sqrt

    rows = [
        played(p, i, (centre + delta) / sqrt(2))
        for p, centre in (("a", 0), ("b", 0.5))
        for i, delta in enumerate((-2, 0, 0, 2))
    ]
    decision = resolve(rows, rules(slump_weight=0), [])
    # Match variance 8/4 = 2. Session variance (8 - 2*2)/4 = 1.
    for found in decision.players.values():
        assert found.error == pytest.approx(sqrt(2 / 4 + 1 / 2))


def test_multiple_players_losing_the_same_match_keep_gaps_and_binary_zero_distinct():
    original = noisy("a", 0.5, 8, 1) + noisy("b", 0, 8, 2)
    lost = [
        a.model_copy(update={"share": None, "readings": {}}) if a.order == 0 else a
        for a in original
    ]
    decision = resolve(lost, rules(), [])
    assert decision.outcome == "not supported"
    for player in decision.players.values():
        assert player.gaps == {"time lost": 1, "component unreadable": 2}
    binary = rules(roles={"forward": {"flag": EVEN | {"family": "flag", "expected": 0.5}}})
    own = [
        played("a", i, 0, readings={"flag": Reading(state="measured", value=i % 2)})
        for i in range(6)
    ]
    partial = own[0].model_copy(update={"readings": {"flag": Reading(state="disputed")}})
    result = resolve([partial, *own[1:]], binary, []).players["synthetic-a"]
    assert result.states == {"disputed": 1, "measured": 3, "true zero": 2}
    assert result.low < merit(own, binary) < result.high
