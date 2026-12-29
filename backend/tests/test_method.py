"""The synthetic judging procedure. Each test pins an approved decision or a safeguard."""

import ast
import os
import random
import subprocess
import sys
from math import inf, sqrt
from pathlib import Path

import pytest
from app.judging import method
from app.judging.method import Appearance, Override, Reading, Rules, benchmark, record
from test_scripts import load

EVEN = {
    "weight": 1,
    "expected": 10,
    "spread": 2,
    "reliability": "validated",
    "confirmed_for": ["own", "any"],
}
PAIR = 0.5**0.5  # Spread of the average of two independent statistics.
RULES = {
    "name": "test",
    "status": "experimental",
    "roles": {
        "forward": {
            "spread": PAIR,
            "error": 0,
            "spread_error": 0,
            "reference": [],
            "components": {
                "chances": EVEN | {"domain": "creation", "family": "creation"},
                "shots": EVEN | {"domain": "finishing", "family": "shooting"},
            },
        },
        "defender": {
            "spread": PAIR,
            "error": 0,
            "spread_error": 0,
            "reference": [],
            "components": {
                "regains": EVEN | {"domain": "defending", "family": "regains"},
                "errors": EVEN | {"domain": "possession", "family": "errors", "weight": -1},
            },
        },
    },
    "match_cap": 3,
    "decisive_weight": 2,
    "context_limit": 0.3,
    "cover_limit": 0.1,
    "achievement_limit": 0.1,
    "shared_limit": 0.4,
    "gap_low": -2,
    "gap_high": 2,
    "own_pro_low": 0.8,
    "unmeasured": {"off-ball work": 0.01},
    "session_share": 0.3,
    "least_information": 4,
    "least_coverage": 0.75,
    "match_error": 0.3,
    "session_error": 0.1,
    "margin": 1.645,
}
LOST = {"share": None, "readings": {}}


def resolve(evidence, chosen, alternatives=(), *, window="January", complete=True):
    return method.resolve(evidence, chosen, alternatives, window=window, complete=complete)


def rules(**changes) -> Rules:
    return Rules.model_validate(RULES | changes)


def played(player: str, n: int, level: float, role: str = "forward", **changes) -> Appearance:
    """One full, ordinary match at `level` spreads above what the role expects."""
    share = changes.get("share", 1.0)
    components = RULES["roles"][role]["components"]
    signs = {name: 1 if c["weight"] > 0 else -1 for name, c in components.items()}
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
        "controller": "own",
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


def part(role: str, name: str, **changes) -> dict:
    """The rules' roles with one component changed."""
    found = RULES["roles"][role]
    changed = found["components"] | {name: found["components"][name] | changes}
    return RULES["roles"] | {role: found | {"components": changed}}


CLEAR = noisy("a", 1.5, 20, 1) + noisy("b", 0, 20, 2) + noisy("c", -0.2, 20, 3)


# Boundaries.


def test_the_report_describes_this_version():
    report = Path(__file__).parents[2] / "docs" / "phase-3c.md"
    assert f"Candidate `{method.METHOD_VERSION}`" in report.read_text(encoding="utf-8")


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
    decision = resolve(CLEAR, rules())
    assert (decision.outcome, decision.leaders) == ("confirmed", ("synthetic-a",))
    assert "names no award winner" in decision.notice


# Decisions 1, 3 and 4: merit, consistency and volume.


def test_merit_ignores_volume_while_certainty_does_not():
    short, long = (
        resolve(season("b", [1.0, 0.0] * n), rules()).players["synthetic-b"] for n in (3, 12)
    )
    assert short.merit == pytest.approx(long.merit)
    assert short.error > long.error and short.information < long.information


def test_a_spectacular_guest_leads_provisionally_and_nobody_is_promoted_past_them():
    """Decisions 1 and 15. The guest cannot win, and the award does not pass to the next."""
    decision = resolve([*CLEAR, played("d", 0, 2.1)], rules())
    guest = decision.players["synthetic-d"]
    assert guest.merit > decision.players["synthetic-a"].merit
    assert (decision.leaders, guest.standing) == (("synthetic-d",), "provisional")
    assert (decision.outcome, guest.shortfalls) == (
        "provisional",
        ("too little independent playing time",),
    )
    assert "too little independent playing time" in decision.reason
    ordinary = resolve([*CLEAR, played("d", 0, 0.0)], rules())
    assert (ordinary.outcome, ordinary.leaders) == ("confirmed", ("synthetic-a",))


def test_evidence_is_measured_in_independent_time_and_not_in_matches():
    """The same 12 matches say more when they come from more sessions, whatever was played."""

    def information(per_session, **changes):
        own = [
            played("x", n, 0.0, session=f"synthetic-s{n // per_session}", **changes)
            for n in range(12)
        ]
        return resolve(own, rules()).players["synthetic-x"].information

    assert information(1) == pytest.approx(12)
    assert information(6) < information(2) < information(1)
    assert information(6) == pytest.approx(2 / (0.3 + 0.7 / 6))
    assert information(2, share=0.5) < information(2)
    assert information(2, controller="any") < information(2)


def test_a_poor_match_costs_the_same_wherever_it_falls_and_however_it_is_split():
    """Overlapping spells charged one poor match up to eight times (review of version 3)."""
    where = [merit(season("a", [0.1] * i + [-2.0] + [0.1] * (15 - i))) for i in (0, 7, 15)]
    assert where == [pytest.approx((15 * 0.1 - 2.0) / 16 / PAIR)] * 3
    assert merit(season("a", [-0.5] * 7)) == pytest.approx(merit(season("a", [-0.5] * 8)))
    assert merit(season("a", [-0.5] * 16, share=0.25)) == pytest.approx(
        merit(season("a", [-0.5] * 16))
    )
    whole = [*season("a", [0.1] * 7), played("a", 7, -2.0)]
    split = [*season("a", [0.1] * 7), *(played("a", 7 + n, -2.0, share=0.25) for n in range(4))]
    assert merit(split) == pytest.approx(merit(whole))


def test_a_slump_lowers_merit_for_good_and_the_course_shows_it():
    """Decision 19. No later play erases it, no recency, and nothing extra for being steady."""
    slump, steady = [-1.0] * 8 + [0.5] * 16, [0.5] * 24
    assert merit(season("a", slump)) < merit(season("a", steady)) - 0.5
    assert merit(season("a", slump[::-1])) == pytest.approx(merit(season("a", slump)))
    found = resolve(season("a", slump), rules()).players["synthetic-a"]
    assert found.course == pytest.approx([-1.0 / PAIR, 0.5 / PAIR, 0.5 / PAIR])
    assert merit(season("a", [0.5] * 16)) == pytest.approx(merit(season("a", [0, 1] * 8)))
    with_break = [a.model_copy(update={"order": a.order * 50}) for a in season("a", slump)]
    assert merit(with_break) == merit(season("a", slump))
    # A long match on the border counts in both parts, so splitting it changes nothing.
    own = resolve(season("a", [1.0, 0.0, 0.0, 0.0]), rules()).players["synthetic-a"]
    assert own.course == pytest.approx([0.75 / PAIR, 0, 0])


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
    found = resolve(gap, rules()).players["synthetic-a"]
    assert found.low < found.merit < found.high
    assert found.gaps == {"component unreadable": 1}
    assert resolve(zeroed, rules()).players["synthetic-a"].states["true zero"] == 1


def test_playing_as_usual_is_always_plausible():
    """Someone far better, or worse, than the plausible values must stay inside their own range."""
    for level in (2.1, -2.1):
        own = season("a", [level] * 6)
        own[0] = own[0].model_copy(update={"share": None, "readings": {}})
        found = resolve(own, rules(gap_low=-0.5, gap_high=0.5), []).players["synthetic-a"]
        assert found.low <= found.merit <= found.high and found.low < found.high


def test_gaps_defer_only_when_they_could_change_the_leader():
    one = [*CLEAR[:-1], CLEAR[-1].model_copy(update=LOST)]
    assert resolve(one, rules()).outcome == "confirmed"
    many = [a.model_copy(update=LOST) if a.order < 6 else a for a in CLEAR]
    decision = resolve(many, rules(least_coverage=0.1))
    assert (decision.outcome, decision.leaders) == ("undetermined", ("synthetic-a",))
    assert "gaps" in decision.reason


def test_gaps_errors_and_unmeasured_work_are_tested_together():
    """The lead survives each of them alone, but not all at once."""
    group = season("a", [0.5] * 20) + season("b", [0.0] * 20) + season("c", [-0.6] * 20)
    gaps = [
        a.model_copy(update=LOST) if (a.player, a.order) == ("synthetic-b", 3) else a for a in group
    ]
    chosen, more = rules(), rules(unmeasured={"off-ball work": 0.1, "recovery runs": 0.05})
    assert resolve(group, chosen).outcome == resolve(gaps, chosen).outcome == "confirmed"
    assert resolve(group, more).outcome == "confirmed"
    decision = resolve(gaps, more)
    lead = decision.leads["synthetic-b"]
    assert decision.outcome == "provisional" and 0 < lead.worst < lead.needed < lead.shown
    assert decision.unmeasured == {"off-ball work": 0.1, "recovery runs": 0.05}


def test_visible_loss_range_includes_the_original_merit_in_this_fixture():
    """Decision 5. This checks a merit interval, not the chance of a new separation."""
    rng = random.Random(4)
    own = season("a", [rng.gauss(0, 1) for _ in range(12)])
    truth = merit(own)
    worst = sorted(own, key=lambda a: a.readings["shots"].value)[:4]
    hidden = [a.model_copy(update=LOST) if a in worst else a for a in own]
    found = resolve(hidden, rules()).players["synthetic-a"]
    assert found.low <= truth <= found.high < merit(own) + 4


def test_an_unknown_role_stays_unknown_and_an_unjudged_one_prevents_a_winner():
    for role, gap in ((None, "role unknown"), ("goalkeeper", "role cannot be judged")):
        keeper = [a.model_copy(update={"role": role}) for a in noisy("d", 0, 20, 6)]
        decision = resolve(CLEAR + keeper, rules())
        found = decision.players["synthetic-d"]
        assert (found.merit, found.standing) == (None, "insufficient evidence")
        assert found.gaps[gap] == 20
        assert decision.outcome == "undetermined" and decision.leaders == ("synthetic-a",)


@pytest.mark.parametrize("tier", ["provisional", "disputed", "unavailable"])
def test_only_validated_statistics_earn_merit_and_the_rest_stay_gaps(tier):
    """Decision 14. A good or a poor count changes nothing until the statistic is validated."""
    chosen = rules(roles=part("forward", "shots", reliability=tier))
    own = season("a", [0.5] * 6)
    good = [
        a.model_copy(
            update={"readings": a.readings | {"shots": Reading(state="measured", value=99)}}
        )
        for a in own
    ]
    found = resolve(own, chosen).players["synthetic-a"]
    assert merit(good, chosen) == found.merit == pytest.approx(0.5 / PAIR)
    assert found.low < found.merit < found.high
    assert found.gaps == {"not validated": 6}
    assert found.domains.keys() == {"creation"}


# Decision 11: work through other characters.


def test_work_through_any_changes_nothing_and_is_kept():
    plain = resolve(CLEAR, rules())
    busy = [
        a.model_copy(update={"other_characters": {"shots": 9.0, "errors": 5.0}})
        if a.player == "synthetic-b"
        else a
        for a in CLEAR
    ]
    decision = resolve(busy, rules())
    assert (decision.outcome, decision.leads) == (plain.outcome, plain.leads)
    for player, before in plain.players.items():
        after = decision.players[player]
        assert (after.merit, after.low, after.high, after.error) == (
            before.merit,
            before.low,
            before.high,
            before.error,
        )
    assert decision.players["synthetic-b"].other_characters == {"shots": 180.0, "errors": 100.0}


def test_time_on_any_moves_no_merit_and_opens_the_range_both_ways():
    """Decision 17. Neither a bonus nor a penalty. Less own time makes a count of good actions
    look better, and the same count of mistakes look worse."""
    own = season("a", [0.5] * 12)
    plain = resolve(own, rules()).players["synthetic-a"]
    for controller in ("any", "unknown"):
        away = [a.model_copy(update={"controller": controller}) for a in own]
        found = resolve(away, rules()).players["synthetic-a"]
        assert (found.merit, found.low) == (plain.merit, plain.low)
        assert found.high > plain.high
    loss = EVEN | {"domain": "possession", "family": "losses", "weight": -1, "expected": 2}
    only = rules(
        own_pro_low=0.5,
        roles={
            "forward": RULES["roles"]["forward"] | {"spread": 1, "components": {"losses": loss}}
        },
    )
    readings = {"losses": Reading(state="measured", value=2)}
    tidy = [played("a", n, 0, controller="any", readings=readings) for n in range(6)]
    found = resolve(tidy, only).players["synthetic-a"]
    assert (found.merit, found.high) == (0, 0) and found.low == pytest.approx(-1)


def test_a_statistic_counts_only_where_its_attribution_was_confirmed():
    """Decision 14. Validated for own-pro play says nothing about play on ANY."""
    chosen = rules(roles=part("forward", "shots", confirmed_for=["own"]))
    for controller, read in (("own", 1.0), ("any", 0.5), ("unknown", 0.5)):
        own = season("a", [0.5] * 6, controller=controller)
        found = resolve(own, chosen).players["synthetic-a"]
        assert found.coverage == pytest.approx(read)
        assert found.gaps.get("not confirmed for this controller", 0) == (6 if read < 1 else 0)


# Decisions 7 and 8: context, cover and achievement.


def test_context_is_symmetric_limited_and_must_be_recorded_first():
    chosen = rules(context_limit=0.3)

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
        resolve([*base, played("a", 9, level, importance=None)], rules()).players["synthetic-a"]
        for level in (1.0, -1.0)
    )
    assert good.low == good.merit < good.high
    assert poor.low < poor.merit == poor.high
    assert good.gaps == {"stakes unknown": 1}


def test_the_range_holds_every_way_of_filling_the_gaps():
    """Brute force over roles, counts, time, stakes and claims. The ends must contain them all."""
    rng = random.Random(8)
    chosen = rules(match_cap=2, shared_limit=0.35)
    for _ in range(150):
        known = season(
            "a", [rng.gauss(0, 1) for _ in range(5)], rng.choice(["forward", "defender"])
        )
        gaps = {
            0: {"readings": {}},
            1: {"role": None, "readings": {}},
            2: {"recorded_before_kickoff": False},
            3: claimed(3),
        }
        hidden = [Appearance.model_validate(a.model_dump() | gaps.get(a.order, {})) for a in known]
        found = resolve(hidden, chosen).players["synthetic-a"]
        assert found.low <= found.merit <= found.high
        for _ in range(20):
            level = {n: rng.uniform(-2, 2) for n in (0, 1)}
            filled = [
                played("a", 0, level[0], known[0].role),
                played("a", 1, level[1], rng.choice(["forward", "defender"])),
                known[2].model_copy(update={"importance": rng.random()}),
                played(
                    "a", 3, 0, known[3].role, **cover(3, round(rng.random(), 3), "achievement")
                ).model_copy(update={"readings": known[3].readings}),
                known[4],
            ]
            assert found.low - 1e-9 <= merit(filled, chosen) <= found.high + 1e-9


def test_a_wrong_reference_matters_between_roles_and_cancels_within_one():
    """Decision 16. It never disqualifies the people in the role."""

    def changed(**facts):
        return rules(roles={role: r | facts for role, r in RULES["roles"].items()})

    ahead = noisy("a", 1.0, 20, 1) + noisy("c", -1, 20, 3)
    for role, unsure, unsupported in (
        ("forward", "confirmed", "confirmed"),
        ("defender", "provisional", "undetermined"),
    ):
        pair = ahead + noisy("b", 0, 20, 2, role)
        plain, wrong, none = (resolve(pair, changed(error=e)) for e in (0, 0.9, None))
        assert (plain.outcome, wrong.outcome, none.outcome) == ("confirmed", unsure, unsupported)
        assert wrong.players == plain.players == none.players
        assert (none.leads["synthetic-b"].needed == inf) == (role == "defender")
    wide = resolve(ahead + noisy("b", 0, 20, 2, "defender"), changed(spread_error=0.7))
    assert wide.outcome == "provisional"


def test_nobody_is_judged_against_a_standard_they_helped_to_set():
    """Version 3 took four fifths of a lone keeper's advantage away as the keeper's own norm."""
    roles = RULES["roles"] | {
        "forward": RULES["roles"]["forward"] | {"reference": ["synthetic-former", "synthetic-b"]}
    }
    decision = resolve(CLEAR, rules(roles=roles))
    assert decision.outcome == "undetermined"
    assert decision.reason == "synthetic-b would be judged against themselves"
    roles["forward"]["reference"].remove("synthetic-b")
    assert resolve(CLEAR, rules(roles=roles)).outcome == "confirmed"


def test_independent_sources_share_one_expectation():
    """Decision 16. The better known source counts for more, and both beat either."""
    value, error = benchmark([(0.0, 0.5), (1.0, 0.25)])
    assert value == pytest.approx(0.8) and error < 0.25
    assert benchmark([(0.3, 0.5)]) == (pytest.approx(0.3), pytest.approx(0.5))


def cover(n: int, quality, kind="cover", **changes):
    facts = {"kind": kind, "event": n, "counted_in": None, "quality": quality, "doubt": 0}
    return {"extras": [facts | changes]}


def claimed(n: int):
    return cover(n, None, "achievement")


def test_cover_and_achievement_are_bounded_and_more_occasions_earn_nothing():
    base = season("a", [0.0] * 6)
    once = [played("a", 0, 0.0, **cover(0, 1.0)), *base[1:]]
    often = [played("a", n, 0.0, **cover(n, 1.0)) for n in range(6)]
    assert merit(once) - merit(base) == pytest.approx(0.1)
    assert merit(often) == pytest.approx(merit(once))
    unproven = resolve([played("a", 0, 0.0, **cover(0, None)), *base[1:]], rules())
    found = unproven.players["synthetic-a"]
    assert found.merit == pytest.approx(merit(base)) and found.high > found.merit


def test_everything_in_one_match_stays_inside_the_shared_limit():
    extras = cover(0, 1.0)["extras"] + cover(1, 1.0, "achievement")["extras"]
    heroic = played("a", 9, 3.0, importance=1.0, extras=extras)
    chosen = rules(shared_limit=0.2, decisive_weight=9)
    found = resolve([*season("a", [0.0] * 5), heroic], chosen).players["synthetic-a"]
    assert found.merit - found.parts["performance"] == pytest.approx(0.2)


def test_one_action_is_never_credited_twice():
    """Decisions 8 and 21. An action is a numbered event, so another name for it is no use."""
    twice = cover(4, 1.0)["extras"] + cover(4, 1.0, "achievement")["extras"]
    with pytest.raises(ValueError, match="credited twice"):
        merit([played("a", 0, 0.0, extras=twice)])
    with pytest.raises(ValueError, match="credited twice"):  # Nor for two people.
        resolve([played(p, 0, 0.0, **cover(4, 1.0)) for p in "ab"], rules())
    counted = resolve([played("a", 0, 0.0, **cover(4, 1.0, counted_in="shots"))], rules())
    found = counted.players["synthetic-a"]
    assert found.merit == found.high == merit([played("a", 0, 0.0)])
    assert found.gaps == {"already counted": 1}
    with pytest.raises(ValueError, match="one component from each family"):
        rules(roles=part("forward", "chances", family="shooting"))
    own = played("a", 0, 0.5)
    more = own.model_copy(
        update={"readings": own.readings | {"rating": Reading(state="measured", value=9.9)}}
    )
    assert merit([more]) == merit([own])
    assert resolve([more], rules()).players["synthetic-a"].uncredited == {"rating": 1}


def test_doubt_about_an_extra_reaches_the_comparison():
    base = season("a", [0.0] * 5)
    sure, unsure = (
        resolve([*base, played("a", 9, 0.0, **cover(1, 0.8, doubt=d))], rules()).players[
            "synthetic-a"
        ]
        for d in (0, 0.5)
    )
    assert sure.low == sure.merit == sure.high == unsure.merit
    assert (unsure.low, unsure.high) == (
        pytest.approx(sure.merit - 0.05),
        pytest.approx(sure.merit + 0.02),
    )


def test_who_would_lead_without_secondary_influence_is_always_shown():
    pair = season("a", [0.5] * 12) + season("b", [0.52] * 12)
    pair[0] = played("a", 0, 0.5, **cover(1, 1.0))
    decision = resolve(pair, rules())
    assert decision.leaders == ("synthetic-a",)
    assert decision.on_performance_alone == ("synthetic-b",)


def test_ea_verdicts_can_never_be_a_component_under_any_name():
    """Decision 18b. Version 3 refused `rating` and accepted `Rating`."""
    for name in ("rating", "ea_rating", "match_rating", "motm", "mom", "man_of_the_match"):
        with pytest.raises(ValueError, match="earn no merit"):
            rules(roles=part("forward", "shots") | {"forward": single(name)})
    for name in ("Rating", "MOTM", "manOfTheMatch", "rating2", "man of the match"):
        with pytest.raises(ValueError, match="pattern"):
            rules(roles={"forward": single(name)})
    with pytest.raises(ValueError, match="earn no merit"):
        rules(roles={"forward": single("shots", family="EA Rating")})


def single(name: str, **changes) -> dict:
    verdict = EVEN | {"domain": "finishing", "family": name} | changes
    return RULES["roles"]["forward"] | {"spread": 1, "components": {name: verdict}}


def test_domains_explain_the_performance():
    own = season("a", [0.4, -0.2, 0.7, 0.1])
    found = resolve(own, rules()).players["synthetic-a"]
    assert sum(found.domains.values()) == pytest.approx(found.parts["performance"])


# Repeats, corrections, names and order.


def test_replays_corrections_order_and_names():
    plain = resolve(CLEAR, rules())
    shuffled = CLEAR * 3
    random.Random(1).shuffle(shuffled)
    assert resolve(shuffled, rules()) == plain
    fixed = CLEAR[0].model_copy(update={"revision": 1, "readings": CLEAR[20].readings})
    expected = merit([fixed.model_copy(update={"revision": 0}), *CLEAR[1:20]])
    for evidence in ([fixed, *CLEAR], [*CLEAR, fixed]):
        corrected = resolve(evidence, rules())
        assert corrected.superseded == 1
        assert corrected.players["synthetic-a"].appearances == 20
        assert corrected.players["synthetic-a"].merit == expected != merit(CLEAR[:20])
    with pytest.raises(ValueError, match="two versions"):
        resolve([*CLEAR, fixed.model_copy(update={"revision": 0})], rules())
    swap = {"synthetic-a": "synthetic-z", "synthetic-b": "synthetic-a"}
    renamed = [a.model_copy(update={"player": swap.get(a.player, a.player)}) for a in CLEAR]
    found = resolve(renamed, rules())
    assert (found.outcome, found.leaders) == (plain.outcome, ("synthetic-z",))
    assert found.players["synthetic-z"] == plain.players["synthetic-a"]


# Decision 9 and the outcomes.


def test_outcomes_that_defer():
    one = resolve(season("a", [1.0] * 4), rules())
    assert (one.outcome, one.leads) == ("undetermined", {})
    # A single qualified contender cannot win by default (decision 24).
    alone = resolve([*noisy("a", 1, 20, 1), played("b", 0, 0)], rules())
    assert alone.players["synthetic-a"].standing == "qualified"
    assert (alone.outcome, "fewer than two" in alone.reason) == ("undetermined", True)
    pair = noisy("a", 0.6, 12, 1)
    twin = [a.model_copy(update={"player": "synthetic-b"}) for a in pair]
    tie = resolve(pair + twin + noisy("c", -2, 12, 9), rules())
    assert (tie.outcome, tie.leaders) == ("undetermined", ("synthetic-a", "synthetic-b"))
    assert tie.reason == "exact tie"
    nobody = resolve([played(p, 0, 0, **LOST) for p in "ab"], rules())
    assert (nobody.outcome, nobody.leaders) == ("undetermined", ())


def test_a_history_that_may_have_holes_confirms_nobody():
    """Decision 22. What left no trace cannot be tested, so someone must vouch for the history."""
    assert resolve(CLEAR, rules()).outcome == "confirmed"
    decision = resolve(CLEAR, rules(), complete=False)
    assert (decision.outcome, decision.leaders) == ("undetermined", ("synthetic-a",))
    assert decision.reason == "matches may be missing without a trace"


def test_an_alternative_can_only_cast_doubt():
    steady, streaky = season("a", [0.5] * 12), season("b", [-1.0] * 6 + [2.2] * 6)
    rest = noisy("c", -2, 12, 7)
    capped = rules(match_cap=1, name="low cap")
    decision = resolve(steady + streaky + rest, rules(), [capped])
    assert (decision.outcome, decision.leaders) == ("undetermined", ("synthetic-b",))
    assert decision.alternatives["1: low cap"].leaders == ("synthetic-a",)
    assert decision.reason == "an alternative changes the leader"
    # The comparison shown stays the primary one, and the other keeps its own.
    strict = rules(margin=30, name="strict")
    doubted = resolve(CLEAR, rules(), [strict])
    assert doubted.outcome == "provisional" and "under an alternative" in doubted.reason
    assert doubted.leads == resolve(CLEAR, rules()).leads
    needed = doubted.alternatives["1: strict"].leads["synthetic-b"].needed
    assert needed == pytest.approx(doubted.leads["synthetic-b"].needed * 30 / 1.645)


def test_an_override_never_touches_or_borrows_the_analysis():
    """Decision 26."""
    clear, close = resolve(CLEAR, rules()), resolve(CLEAR[:40], rules())
    assert (record([clear]).basis, record([clear]).selected) == ("analysis", "synthetic-a")
    unsure = resolve(season("a", [0.1] * 20) + season("b", [0.12] * 20), rules())
    assert (record([unsure]).basis, record([unsure]).selected) == ("deferred", None)
    choice = Override(
        selected="synthetic-b", decided_at="2027-02-01T12:00:00Z", owner_is_contender=True
    )
    chosen = record([unsure, close], choice)
    assert (chosen.basis, chosen.selected) == ("owner override", "synthetic-b")
    assert chosen.analyses == (unsure, close)
    assert record([clear], choice.model_copy(update={"selected": None})).selected is None
    with pytest.raises(ValueError, match="original rules"):
        record([clear, resolve(CLEAR, rules(match_cap=2), [])])
    with pytest.raises(ValueError, match="original rules and window"):
        record([clear, resolve(CLEAR, rules(), window="February")])
    with pytest.raises(ValueError, match="not in the analysis"):
        record([clear], choice.model_copy(update={"selected": "synthetic-z"}))
    with pytest.raises(ValueError, match="needs its analysis"):
        record([], choice)


# Counterexamples from the independent review of version 3, on the seasons it used.

experiments = load("synthetic_method")


def reviewed(seed: int, matches, levels=None, guests: int = 0) -> list[Appearance]:
    """The generator of version 3, draw for draw, so that the reviewed seeds stay the same."""
    rng, found = random.Random(seed), []
    levels = levels or [rng.gauss(0, 0.5) for _ in experiments.SQUAD]
    people = [(role, level, matches) for role, level in zip(experiments.SQUAD, levels, strict=True)]
    for i in range(len(people) + guests):
        role, level, count = people[i] if i < len(people) else ("forward", rng.gauss(0, 0.5), 1)
        weights = experiments.WEIGHTS[role]
        unit, mood = experiments.composite(weights), 0.0
        for n in range(count):
            mood = rng.gauss(0, 1) if n % 4 == 0 else mood
            centre = (level + sqrt(0.3) * mood) * unit
            readings = {
                name: Reading(
                    state="measured", value=10 + 5 * (centre + sqrt(0.7) * rng.gauss(0, 1))
                )
                for name, w in zip(experiments.DOMAINS, weights, strict=True)
                if w
            }
            found.append(experiments.appearance(i, n, role, 1.0, 4, readings))
    return found


def performance(a: Appearance) -> float:
    return method._readable([a], experiments.rules())[0].value


def without(played_, player: str | None, orders) -> list[Appearance]:
    """Lost and known to be lost, for one person or for everyone."""
    return [
        a.model_copy(update=LOST) if a.order in orders and player in (a.player, None) else a
        for a in played_
    ]


def test_review_1_the_award_never_passes_a_guest_who_played_better():
    evidence = reviewed(856, 40, guests=3)
    decision = resolve(evidence, experiments.rules())
    guest, regular = (decision.players[f"synthetic-{i}"].merit for i in (11, 1))
    assert (round(guest, 3), round(regular, 3)) == (1.265, 1.054)  # As in the review.
    assert (decision.outcome, decision.leaders) == ("provisional", ("synthetic-11",))


def test_review_1_an_unreadable_rival_leaves_the_result_open():
    evidence = without(reviewed(59, 40, guests=3), "synthetic-11", {0})
    decision = resolve(evidence, experiments.rules())
    assert decision.outcome == "undetermined" and "gaps" in decision.reason
    assert decision.leads["synthetic-11"].worst < 0 and decision.leads["synthetic-11"].shown is None


@pytest.mark.parametrize("share", [1.0, 0.1])
def test_review_1_steady_teammates_lend_a_guest_no_certainty(share):
    steady = [
        a for p in range(1, 10) for a in season(str(p), [p * 0.1 + 0.08, p * 0.1 - 0.08] * 12)
    ]
    decision = resolve([*steady, played("0", 0, 1.4, share=share)], rules())
    guest = decision.players["synthetic-0"]
    assert (decision.outcome, decision.leaders) == ("provisional", ("synthetic-0",))
    assert guest.standing == "provisional" and guest.information <= 1


def test_review_1_a_defender_read_only_as_a_finisher_is_not_qualified():
    unread = ("defending", "progression", "creation", "possession")
    chosen = experiments.rules(roles=experiments.roles(unread=unread))
    evidence = [a for a in reviewed(1, 24) if a.role == "defender"]
    for found in resolve(evidence, chosen).players.values():
        assert found.standing == "provisional" and found.coverage == pytest.approx(1 / 12)
        assert found.shortfalls == ("too much of the role unread",)


def test_review_4_losing_the_weakest_matches_no_longer_confirms_seed_115():
    evidence = reviewed(115, 24, experiments.TOP_TWO)
    own = sorted(evidence[:24], key=performance)[:3]
    assert [a.order for a in own] == [5, 7, 10]
    before, after = (
        resolve(e, experiments.rules())
        for e in (evidence, without(evidence, "synthetic-0", {5, 7, 10}))
    )
    was, now = (d.players["synthetic-0"] for d in (before, after))
    assert after.outcome != "confirmed"
    assert now.merit > was.merit and now.low <= was.merit
    assert now.error >= was.error and now.information < was.information


def test_review_4_a_known_loss_never_creates_a_confirmation():
    """For any person, or for everyone, in any amount. Whoever would be confirmed afterwards
    was already confirmed on the whole record."""
    chosen, rng, confirmed = experiments.rules(margin=0.5), random.Random(9), 0
    for seed in range(60):
        evidence = reviewed(seed, 24, [0.6, 0.0] + [-1.5] * 8)
        whole, _, _ = method.judge(evidence, chosen)
        for player in ("synthetic-0", "synthetic-1", None):
            own = [a for a in evidence if a.player == (player or "synthetic-0")]
            order = sorted(own, key=performance) if seed % 2 else rng.sample(own, len(own))
            for count in (1, 2, 5):
                lost = without(evidence, player, {a.order for a in order[:count]})
                part_, _, _ = method.judge(lost, chosen)
                if part_.outcome == "confirmed":
                    confirmed += 1
                    assert (whole.outcome, whole.leaders) == ("confirmed", part_.leaders)
    assert confirmed > 20  # Otherwise this shows nothing.


def claimed_instead(a: Appearance) -> dict:
    return {"extras": tuple(e.model_copy(update={"quality": None}) for e in a.extras)}


def test_a_known_loss_hides_no_more_than_the_range_allows():
    """Uneven sessions, short matches and secondary credit, against every way to lose some."""
    rng = random.Random(2)
    for _ in range(200):
        own = [
            played(
                "a",
                n,
                rng.gauss(0, 1.5),
                share=rng.choice([0.2, 0.5, 1.0]),
                session=f"synthetic-s{min(n // 5, 2)}",
                importance=rng.choice([0.0, 1.0]),
                **cover(n, rng.choice([0.0, 0.5, 1.0])),
            )
            for n in range(12)
        ]
        gone = rng.sample(range(12), rng.randint(1, 8))
        full, left = (
            resolve(e, rules()).players["synthetic-a"]
            for e in (own, without(own, "synthetic-a", gone))
        )
        claims = [
            a.model_copy(update=claimed_instead(a)) if a.share is None else a
            for a in without(own, "synthetic-a", gone)
        ]
        unproven = resolve(claims, rules()).players["synthetic-a"]
        for found in (left, unproven):
            assert found.low - 1e-9 <= full.merit <= found.high + 1e-9
            assert found.error >= full.error and found.information <= full.information
            assert found.coverage <= full.coverage


# Counterexamples from the re-review of version 4.


def level(player: int, n: int, by: float, role: str = "forward", **changes) -> Appearance:
    """One full match at exactly `by` spreads above the role, in sessions of four."""
    weights = experiments.WEIGHTS[role]
    readings = {
        name: Reading(state="measured", value=10 + 5 * experiments.composite(weights) * by)
        for name, w in zip(experiments.DOMAINS, weights, strict=True)
        if w
    }
    found = experiments.appearance(player, n, role, 1.0, 4, readings)
    return found.model_copy(update=changes)


def referenced(**errors) -> Rules:
    known = experiments.outside(10) | errors
    return experiments.rules(roles=experiments.roles(error=known))


def lose(evidence, role: str, /, **changes) -> list[Appearance]:
    return [a.model_copy(update=LOST | changes) if a.role == role else a for a in evidence]


@pytest.mark.parametrize("forgotten", [{}, {"role": None}])
def test_rereview_1_losing_a_rivals_second_role_keeps_its_uncertainty(forgotten):
    evidence = [level(0, n, 1.51) for n in range(24)] + [
        level(1, n, 0) if n < 18 else level(1, n, 2.95, "goalkeeper") for n in range(24)
    ]
    whole = resolve(evidence, referenced())
    left = resolve(lose(evidence, "goalkeeper", **forgotten), referenced())
    before, after = (d.leads["synthetic-1"] for d in (whole, left))
    assert (round(before.worst, 4), round(before.needed, 4)) == (0.6725, 0.6913)  # As reviewed.
    assert round(after.worst, 4) == 0.56 and after.needed > before.needed
    assert whole.outcome == left.outcome == "provisional"
    rival = left.players["synthetic-1"]
    assert rival.by_role.keys() == {"forward"} and rival.exposure["goalkeeper"].share[1] >= 0.25
    assert rival.unread_roles == (() if forgotten else ("goalkeeper",))


@pytest.mark.parametrize("forgotten", [{}, {"role": None}])
def test_rereview_1_a_lost_role_without_a_reference_still_defers(forgotten):
    evidence = [
        level(0, n, 1.5) if n < 20 else level(0, n, 0.2, "goalkeeper") for n in range(24)
    ] + [level(1, n, 0) for n in range(24)]
    chosen = referenced(goalkeeper=None)
    for found in (evidence, lose(evidence, "goalkeeper", **forgotten)):
        decision = resolve(found, chosen)
        assert decision.outcome == "undetermined"
        assert "no independent reference" in decision.reason


def test_rereview_1_losses_in_one_shared_role_still_cancel_its_reference():
    """Everyone played forward, so a wrong expectation moves all of them alike."""
    evidence = [level(p, n, 1.5 - 1.5 * p) for p in (0, 1) for n in range(24)]
    lost = [
        a.model_copy(update=LOST) if a.player[-1] == "1" and a.order < 2 else a for a in evidence
    ]
    decision = resolve(lost, referenced(forward=None))
    assert decision.outcome == "confirmed"
    assert decision.players["synthetic-1"].exposure["forward"].share == (1.0, 1.0)


def test_rereview_1_mixed_roles_losses_and_stakes_never_create_a_confirmation():
    """Whole known matches, with the role kept or forgotten, for one person or everyone."""
    rng, confirmed = random.Random(12), 0
    errors = {"forward": 0.1, "midfielder": 0.2, "defender": 0.3, "goalkeeper": 0.6}
    chosen = experiments.rules(
        margin=0.4, roles=experiments.roles(error=errors, spread_error=0.1), least_coverage=0.5
    )
    for _ in range(60):
        stakes = [rng.choice([0.0, 0.0, 1.0]) for _ in range(16)]
        evidence = []
        for p, by in enumerate((rng.uniform(0.8, 2), 0.0, -0.5)):
            usual, other = rng.sample(list(errors), 2)
            evidence += [
                level(p, n, by + rng.gauss(0, 0.8), role, importance=stakes[n])
                for n in range(16)
                for role in [other if rng.random() < 0.3 else usual]
            ]
        whole = resolve(evidence, chosen)
        for player in ("synthetic-0", "synthetic-1", None):
            gone = set(rng.sample(range(16), rng.choice([1, 2, 4])))
            for forgotten in ({}, {"role": None}, {"importance": None}):
                kept = [
                    a.model_copy(update=forgotten) if a.share is None else a
                    for a in without(evidence, player, gone)
                ]
                left = resolve(kept, chosen)
                for rival, lead in left.leads.items():
                    if left.leaders == whole.leaders:
                        assert lead.needed >= whole.leads[rival].needed - 1e-9
                if left.outcome == "confirmed":
                    confirmed += 1
                    assert (whole.outcome, whole.leaders) == ("confirmed", left.leaders)
    assert confirmed > 20  # Otherwise this shows nothing.


def test_rereview_2_the_margin_weighs_matches_as_merit_does():
    """One decisive session counts for more, so an error shared by it reaches further."""

    def pair(**first):
        return [
            level(p, n, 0.577 * (p == 0), **(first if n < 4 else {}))
            for p in (0, 1)
            for n in range(24)
        ]

    plain, decisive, unknown = (
        resolve(pair(**first), experiments.rules())
        for first in ({}, {"importance": 1.0}, {"importance": None})
    )
    needed = [round(d.leads["synthetic-1"].needed, 5) for d in (plain, decisive)]
    assert needed == [0.47487, 0.48184]  # As in the review.
    assert [plain.outcome, decisive.outcome] == ["confirmed", "provisional"]
    assert unknown.leads["synthetic-1"].needed >= decisive.leads["synthetic-1"].needed
    # Merit that cannot follow the stakes keeps the plain margin.
    level_ = resolve(pair(importance=1.0), experiments.rules(context_limit=0))
    assert round(level_.leads["synthetic-1"].needed, 5) == 0.47487


def test_rereview_3_completeness_and_window_are_declared_and_kept():
    yes, no = (resolve(CLEAR, rules(), complete=c) for c in (True, False))
    assert (yes.outcome, yes.complete) == ("confirmed", True)
    assert (no.outcome, no.complete) == ("undetermined", False)
    other = resolve(CLEAR, rules(), window="February")
    assert len({d.input_fingerprint for d in (yes, no, other)}) == 3
    for wrong in ("false", "true", 0, 1, None):
        with pytest.raises(ValueError, match="complete"):
            resolve(CLEAR, rules(), complete=wrong)
    for wrong in ("", None):
        with pytest.raises(ValueError, match="window"):
            resolve(CLEAR, rules(), window=wrong)


def test_rereview_3_the_reference_experiment_counts_the_methods_own_verdict(monkeypatch):
    monkeypatch.setattr(experiments, "RUNS", 4)
    verdict = method.Verdict("confirmed", ("synthetic-9",), "", {})
    monkeypatch.setattr(method, "judge", lambda *_: (verdict, {}, {}))
    _, _, rows = experiments.references()
    for i in (0, 1, 2, 3):
        _, _, *others, keeper, equals, anyone, _ = rows[i]()
        assert others == ["0.0%, 0.0%"] * 3 and keeper == equals == "100.0%, 100.0%"
        assert anyone == 1


# The experiments in scripts/synthetic_method.py.


def test_a_strong_month_is_part_of_the_truth(monkeypatch):
    """Version 3 called it wrong whenever the better player had the weaker month."""
    monkeypatch.setattr(experiments, "RUNS", 60)
    form = experiments.World(form=lambda i, n: 1.5 if i == 1 else 0.0)
    s = experiments.simulate(
        experiments.fixed([0.5] + [0.0] * 9, form), experiments.rules(), watched=1
    )
    assert s["watched", experiments.STRICT] > 0.5
    assert s.count["wrong", experiments.STRICT] == 0


def test_twins_did_the_same_and_only_the_record_differs():
    world = experiments.World(swapped=-0.8)
    window = experiments.twins(0.0, world)(random.Random(3))
    assert window.real[0] == window.real[1] and window.truth[0] == window.truth[1]
    first, second = ([a for a in window.played if a.player == f"synthetic-{i}"] for i in (0, 1))
    assert [a.readings for a in first] != [a.readings for a in second]
    near = experiments.twins(0.1)(random.Random(3))
    assert near.truth[0] - near.truth[1] == pytest.approx(0.1, abs=0.02)


@pytest.mark.parametrize("swapped", [0.0, -0.8])
def test_two_who_did_the_same_are_rarely_separated(monkeypatch, swapped):
    """Smoke test. The report has the calibration."""
    monkeypatch.setattr(experiments, "RUNS", 200)
    s = experiments.simulate(
        experiments.twins(0.0, experiments.World(swapped=swapped)), experiments.rules()
    )
    assert s["confirmed", experiments.STRICT] <= 0.12


@pytest.mark.parametrize("name", list(experiments.EXPERIMENTS))
def test_every_experiment_runs(monkeypatch, name):
    monkeypatch.setattr(experiments, "RUNS", 10 if name == "methods" else 2)
    title, columns, rows = experiments.EXPERIMENTS[name]()
    assert title.startswith(name)
    for row in (rows[0], rows[-1]):
        cells = row()
        assert len(cells) == len(columns)
        assert all(isinstance(cell, str | float) for cell in cells)


def test_the_experiments_judge_as_the_method_does():
    """They skip the checks and fingerprints of `resolve` and nothing else."""
    chosen = experiments.rules()
    for trial in (experiments.varied(), experiments.visited(3, 1, lost=True)):
        evidence = trial(random.Random(5)).played
        fast, _, players = method.judge(evidence, chosen)
        full = resolve([Appearance.model_validate(a.model_dump()) for a in evidence], chosen)
        assert (fast.outcome, fast.leaders, fast.leads) == (full.outcome, full.leaders, full.leads)
        assert players == full.players


def test_an_interval_says_how_little_few_cases_show():
    assert experiments.interval(0, 112) == "0 of 112 (0.0 to 3.3%)"  # As in the review.
    assert experiments.interval(4, 66).endswith("(2.4 to 14.6%)")


def test_resolve_rechecks_copies_constructed_objects_and_nested_readings():
    for field in ("player", "match", "session"):
        with pytest.raises(ValueError, match=field):
            resolve([CLEAR[0].model_copy(update={field: "123"})], rules())
    bad = rules().model_copy(update={"status": "approved"})
    with pytest.raises(ValueError, match="status"):
        resolve(CLEAR, bad, [])
    with pytest.raises(ValueError, match="status"):
        resolve(CLEAR, rules(), [bad])
    own = played("a", 1, 0)
    own.readings["shots"] = Reading.model_construct(state="disputed", value=99)
    with pytest.raises(ValueError, match="measured"):
        resolve([own], rules())


def test_contradictory_match_facts_are_refused():
    with pytest.raises(ValueError, match="order"):
        resolve([CLEAR[0], played("a", 8, 1, order=0)], rules())
    with pytest.raises(ValueError, match="stakes"):
        resolve([CLEAR[0], played("b", 0, 1, importance=1.0)], rules())


def test_a_fully_unreadable_contender_can_always_have_been_better():
    guest = played("d", 0, 0, **LOST)
    decision = resolve([*CLEAR, guest], rules(gap_low=-0.1, gap_high=0.1))
    found = decision.players["synthetic-d"]
    assert found.merit is None and found.high >= 3
    assert decision.outcome == "undetermined"


def test_a_tie_that_depends_on_missing_values_is_unsupported():
    pair = noisy("a", 1, 8, 4) + noisy("b", 1, 8, 4)
    gap = played("b", 9, 0, **LOST)
    decision = resolve([*pair, gap, *noisy("c", -1, 12, 8)], rules())
    assert len(decision.leaders) == 2
    assert decision.outcome == "undetermined"


def test_an_alternative_without_support_or_separation_cannot_confirm_a_leader():
    missing = rules(roles={"defender": RULES["roles"]["defender"]})
    assert resolve(CLEAR, rules(), [missing]).outcome == "undetermined"
    strict = rules(margin=20)
    assert resolve(CLEAR, rules(), [strict]).outcome == "provisional"
    assert resolve(CLEAR, strict, [rules()]).outcome == "provisional"


def test_an_unproven_extra_can_dilute_an_existing_average():
    known = played("a", 0, 1, **cover(0, 1.0))
    claim = played("a", 1, 1, **cover(1, None))
    found = resolve([known, claim], rules()).players["synthetic-a"]
    assert found.low == merit([known, played("a", 1, 1, **cover(1, 0.0))])
    assert found.low < found.merit == found.high


def test_lost_denominators_with_measured_counts_allow_short_exposures():
    base = season("a", [0.0] * 4)
    lost = played("a", 5, 0, share=None)
    chosen = rules(gap_low=-0.1, gap_high=0.1)
    found = resolve([*base, lost], chosen).players["synthetic-a"]
    short = lost.model_copy(update={"share": 0.5})
    assert found.high >= merit([*base, short], chosen) > found.merit


def test_multiple_lost_durations_vary_independently_with_role_and_context():
    base = season("a", [1.3] * 4)
    chosen = rules(gap_low=-0.5, gap_high=0.5, decisive_weight=5)
    hidden = [played("a", n, 0, importance=None, **LOST) for n in (4, 5)]
    found = resolve(base + hidden, chosen).players["synthetic-a"]
    for t in (0.01, 0.6, 1.0):
        for u in (0.01, 0.6, 1.0):
            for level in (-0.5, 0.5):
                filled = [
                    played("a", 4, level, share=t, importance=1.0),
                    played("a", 5, level, "defender", share=u),
                ]
                value = merit(base + filled, chosen)
                assert found.low - 1e-12 <= value <= found.high + 1e-12


def test_guests_leave_regulars_unchanged():
    with_none, with_three = (
        experiments.invent(random.Random(1), [0.0] * (10 + n), experiments.World(line_up=line_up))
        for n, line_up in ((0, experiments.SQUAD), (3, [*experiments.SQUAD, *["forward"] * 3]))
    )
    assert with_none.played == with_three.played[:240]
    assert with_none.truth == with_three.truth[:10]


def test_reproduction_preserves_the_inputs_and_distinguishes_rules_from_research():
    chosen = rules()
    original = [a.model_dump() for a in CLEAR]
    plain = resolve(CLEAR, chosen)
    repeated = resolve(
        (Appearance.model_validate_json(a.model_dump_json()) for a in reversed(CLEAR)),
        Rules.model_validate_json(chosen.model_dump_json()),
        [],
    )
    assert repeated == plain
    assert [a.model_dump() for a in CLEAR] == original
    assert plain.method_version == method.METHOD_VERSION
    # Another process orders sets differently. The fingerprint may not depend on it.
    code = "import test_method as t; print(t.resolve(t.CLEAR, t.rules()).rules_fingerprint)"
    here = Path(__file__).parent
    for seed in ("1", "2"):
        environment = os.environ | {
            "PYTHONHASHSEED": seed,
            "PYTHONPATH": os.pathsep.join([str(here), str(here.parent)]),
        }
        found = subprocess.run(
            [sys.executable, "-c", code],
            env=environment,
            capture_output=True,
            text=True,
            check=True,
        )
        assert found.stdout.strip() == plain.rules_fingerprint
    varied = resolve(CLEAR, chosen, [rules(match_cap=2)])
    assert varied.input_fingerprint == plain.input_fingerprint
    assert varied.rules_fingerprint != plain.rules_fingerprint
    tagged = CLEAR[0].model_copy(update={"other_characters": {"mistakes": 3}})
    busy = resolve([tagged, *CLEAR[1:]], chosen)
    assert busy.rules_fingerprint == plain.rules_fingerprint
    assert busy.input_fingerprint != plain.input_fingerprint
    assert busy.outcome == plain.outcome


def test_multiple_players_losing_the_same_match_keep_gaps_and_binary_zero_distinct():
    original = noisy("a", 0.5, 8, 1) + noisy("b", 0, 8, 2)
    lost = [a.model_copy(update=LOST) if a.order == 0 else a for a in original]
    decision = resolve(lost, rules())
    for player in decision.players.values():
        assert player.gaps == {"time lost": 1, "component unreadable": 2}
    flag = EVEN | {"domain": "defending", "family": "flag", "expected": 0.5}
    binary = rules(
        roles={"forward": RULES["roles"]["forward"] | {"spread": 1, "components": {"flag": flag}}}
    )
    own = [
        played("a", i, 0, readings={"flag": Reading(state="measured", value=i % 2)})
        for i in range(6)
    ]
    partial = own[0].model_copy(update={"readings": {"flag": Reading(state="disputed")}})
    result = resolve([partial, *own[1:]], binary, []).players["synthetic-a"]
    assert result.states == {"disputed": 1, "measured": 3, "true zero": 2}
    assert result.low < merit(own, binary) < result.high
