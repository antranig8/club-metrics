"""Run Phase 3C on preselected synthetic seasons. Results: docs/phase-3c.md.

Every number here is a scenario input, never a proposed weight, limit or threshold. Players are
invented, and `synthetic-` identifiers are all the method accepts. A level is how many spreads
above the role's norm someone plays on average. One match varies by 1 around it.

    uv run --frozen python scripts/synthetic_method.py [experiment ...]
"""

import random
import sys
from collections import Counter, defaultdict
from collections.abc import Callable
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from math import sqrt
from statistics import fmean

from app.judging.method import Appearance, Extra, Reading, Rules, _match_result, resolve

RUNS = 1000  # Standard error of a percentage: at most 1.6 points.
EXPECTED, BETWEEN = 10, 5  # A typical count and its spread, for every statistic.
SPREAD = 0.5
SESSION = 0.3  # Share of variation that a session has in common.
STATISTICS = ("creation", "finishing", "passing", "defending")
ROLES = {
    "forward": (2, 3, 1, 0),
    "midfielder": (2, 1, 2, 1),
    "defender": (0, 0, 1, 3),
    "goalkeeper": (0, 0, 1, 2),
}
SQUAD = ["forward"] * 3 + ["midfielder"] * 4 + ["defender"] * 2 + ["goalkeeper"]
BASE = {
    "name": "scenario",
    "status": "experimental",
    "roles": {
        role: {
            name: {"family": name, "weight": w, "expected": EXPECTED, "spread": BETWEEN, "error": 0}
            for name, w in zip(STATISTICS, weights, strict=True)
            if w
        }
        for role, weights in ROLES.items()
    },
    "match_cap": 3,
    "slump_length": 4,
    "slump_below": -0.5,
    "slump_weight": 0,
    "decisive_weight": 1,
    "context_limit": 0,
    "cover_limit": 0,
    "achievement_limit": 0,
    "shared_limit": 0,
    "gap_low": -1.5,
    "gap_high": 1.5,
    "wrong_leader_risk": 0.1,
}
LOST = {"share": None, "readings": {}}
Season = list[Appearance]


def rules(**changes) -> Rules:
    return Rules.model_validate(BASE | changes)


def scale(role: str) -> float:
    weights = [w for w in ROLES[role] if w]
    return sum(weights) / sqrt(sum(w * w for w in weights))


def season(
    rng: random.Random,
    player: int,
    role: str,
    level: float,
    matches: int,
    per_session: int = 4,
    shift: Callable[[int], float] = lambda n: 0.0,
    draw: Callable[[random.Random], float] = lambda rng: rng.gauss(0, 1),
) -> Season:
    """Each match result has variance 1 around `level`, partly shared within a session."""
    found, mood = [], 0.0
    names = [n for n, w in zip(STATISTICS, ROLES[role], strict=True) if w]
    for n in range(matches):
        if n % per_session == 0:
            mood = rng.gauss(0, 1)
        centre = (level + shift(n) + sqrt(SESSION) * mood) / scale(role)
        noise = sqrt(1 - SESSION)
        found.append(
            Appearance.model_construct(
                player=f"synthetic-{player}",
                match=f"synthetic-{n}",
                session=f"synthetic-{n // per_session}",
                order=n,
                role=role,
                share=1.0,
                readings={
                    name: Reading.model_construct(
                        state="measured", value=EXPECTED + BETWEEN * (centre + noise * draw(rng))
                    )
                    for name in names
                },
                other_characters={},
                importance=0.0,
                recorded_before_kickoff=True,
                extras=(),
                revision=0,
            )
        )
    return found


def with_(appearances: Season, chosen: Callable[[Appearance], bool], **changes) -> Season:
    return [a.model_copy(update=changes) if chosen(a) else a for a in appearances]


EQUAL = [0.0] * 10
TOP_TWO = [0.0, 0.0] + [-1.5] * 8  # A tied lead. Any separation here is a false positive.


def different(rng: random.Random) -> list[float]:
    return [rng.gauss(0, SPREAD) for _ in SQUAD]


def result(a: Appearance, chosen: Rules) -> float:
    """The actual role-weighted, capped result before the scenario hides a record."""
    value = _match_result(a, chosen.roles[a.role], chosen.match_cap, None)
    assert value is not None
    return value


Trial = Callable[[random.Random], tuple[Season, list[float]]]  # Evidence and true levels.


def simulate(
    trial: Trial, chosen: Rules, watched: int = 0, *, separated_seeds: set[int] | None = None
) -> dict[str, float]:
    """How the procedure ends, and how often player `watched` leads or is separated."""
    count = Counter()
    for seed in range(RUNS):
        played, truth = trial(random.Random(seed))
        decision = resolve(played, chosen, [])
        count[decision.outcome] += 1
        if len(decision.leaders) != 1:
            continue
        leader = int(decision.leaders[0].removeprefix("synthetic-"))
        count["leads"] += leader == watched
        count["short"] += leader % 2
        if decision.outcome == "separated":
            if separated_seeds is not None and leader == watched:
                separated_seeds.add(seed)
            count["watched"] += leader == watched
            count["right"] += truth[leader] == max(truth) and truth.count(max(truth)) == 1
            count["short separated"] += leader % 2
            count["guest"] += leader >= len(SQUAD)
    share = {name: n / RUNS for name, n in count.items()}
    separated = count["separated"] or float("nan")
    share["right"] = count["right"] / separated
    share["short separated"] = count["short separated"] / separated
    return defaultdict(float, share)


def squad(
    rng: random.Random,
    truth: list[float],
    matches: Callable[[int], int] | int = 40,
    roles: list[str] = SQUAD,
    **options,
) -> Season:
    count = matches if callable(matches) else lambda i: matches
    return [
        a
        for i, (role, level) in enumerate(zip(roles, truth, strict=True))
        for a in season(rng, i, role, level, count(i), **options)
    ]


def pct(value: float) -> str:
    return "none" if value != value else f"{100 * value:.1f}%"


# Experiments. Each gives a title, columns and one function per row, so rows run in parallel.

Row = Callable[[], list[object]]
Experiment = tuple[str, list[str], list[Row]]


def awards() -> Experiment:
    def row(name, truth, matches, risk):
        def trial(rng):
            levels = truth or different(rng)
            return squad(rng, levels, matches), levels

        s = simulate(trial, rules(wrong_leader_risk=risk))
        right = "" if truth else s["right"]
        cells = [s["not supported"], s["close, stable"], s["separated"], right]
        return [name, str(matches), f"{risk:.0%}", *cells]

    cases = (("All equal", EQUAL), ("Two level at the top", TOP_TWO), ("Different", None))
    return (
        "awards · how often is anyone separated, and how often wrongly?",
        [
            "Players",
            "Matches each",
            "Risk setting",
            "Not supported",
            "Close",
            "Separated",
            "Separated leader truly best",
        ],
        [
            partial(row, name, truth, matches, risk)
            for name, truth in cases
            for matches in (8, 24, 60)
            for risk in (0.05, 0.1, 0.2)
        ],
    )


def attendance() -> Experiment:
    def row(name, truth):
        best = Counter()

        def trial(rng):
            levels = truth or different(rng)
            best[levels.index(max(levels)) % 2] += 1
            return squad(rng, levels, lambda i: 10 if i % 2 else 40), levels

        s = simulate(trial, rules())
        fair = 0.5 if truth else best[1] / RUNS
        return [name, fair, s["short"], s["separated"], s["short separated"]]

    cases = (("All equal", EQUAL), ("Two level at the top", TOP_TWO), ("Different", None))
    return (
        "attendance · half have 10 matches, half have 40",
        [
            "Players",
            "Fair share",
            "Short records lead",
            "Anyone separated",
            "Of these, short records",
        ],
        [partial(row, *case) for case in cases],
    )


def stopping() -> Experiment:
    def row(least):
        chosen = rules()

        def trial(rng):
            played = squad(rng, EQUAL)
            own = played[:40]
            for n in range(least, 40, 4):
                if fmean(result(a, chosen) for a in own[:n]) > 0.5:
                    return own[:n] + played[40:], EQUAL
            return played, EQUAL

        s = simulate(trial, rules())
        return [f"{least} matches", s["leads"], s["separated"], s["watched"]]

    return (
        "stopping · one of ten equals stops after a strong run (fair share 10%)",
        ["Stops no earlier than", "They lead", "Anyone separated", "They are separated"],
        [partial(row, least) for least in (4, 12, 20, 40)],
    )


def lost_records() -> Experiment:
    def row(who, truth, name, lose, weakest, visible):
        chosen = rules()

        def trial(rng):
            levels = truth or different(rng)
            played = squad(rng, levels, 24)
            own = played[:24]
            order = sorted(own, key=lambda a: result(a, chosen)) if weakest else rng.sample(own, 24)
            gone = {a.order for a in order[:lose]}
            kept = [a for a in own if a.order not in gone]
            lost = [a.model_copy(update=LOST) for a in own if a.order in gone]
            return kept + (lost if visible else []) + played[24:], levels

        s = simulate(trial, rules())
        seen = ("visible" if visible else "no trace") if lose else ""
        return [who, name, seen, s["leads"], s["not supported"], s["separated"], s["watched"]]

    cases = [("Nothing", 0, False, True)]
    for visible in (True, False):
        cases += [("3 of 24 at random", 3, False, visible), ("3 weakest", 3, True, visible)]
        cases += [("8 weakest", 8, True, visible)]
    return (
        "lost_records · one of ten players loses match records",
        [
            "Players",
            "They lose",
            "Loss",
            "They lead",
            "Not supported",
            "Anyone separated",
            "They are separated",
        ],
        [
            partial(row, who, truth, *case)
            for who, truth in (("Two level at the top", TOP_TWO), ("Different", None))
            for case in cases
        ],
    )


def gap_range() -> Experiment:
    def row(reach):
        def trial(rng, lose, weakest):
            played = squad(rng, TOP_TWO, 24)
            own = (
                sorted(played[:24], key=lambda a: result(a, chosen))
                if weakest
                else rng.sample(played[:24], 24)
            )
            gone = {a.order for a in own[:lose]}
            lost = with_(played[:24], lambda a: a.order in gone, **LOST)
            return lost + played[24:], TOP_TWO

        chosen = rules(gap_low=-reach, gap_high=reach)
        cases = ((0, True), (3, True), (3, False))
        observed = [set() for _ in cases]
        none, weak, chance = (
            simulate(partial(trial, lose=n, weakest=w), chosen, separated_seeds=seeds)
            for (n, w), seeds in zip(cases, observed, strict=True)
        )
        cells = [
            none["watched"],
            weak["watched"],
            chance["watched"],
            chance["not supported"],
            str(len(observed[1] - observed[0])),
            str(len(observed[2] - observed[0])),
        ]
        return [f"±{reach}", *cells]

    return (
        "gap_range · one of two level leaders visibly loses 3 of 24 matches",
        [
            *("Plausible range for a gap", "Separated with nothing lost"),
            *("Separated without the 3 weakest", "Separated without 3 at random"),
            "Not supported without 3 at random",
            "New separations for that player (weakest)",
            "New separations for that player (random)",
        ],
        [partial(row, reach) for reach in (1.0, 1.5, 2.0, 3.0)],
    )


def thin_records() -> Experiment:
    def row(guests, matches):
        def trial(rng):
            # Pair the regulars across all cases. Adding a guest must not redraw them.
            levels = different(rng)
            played = squad(rng, levels)
            for i in range(guests):
                levels.append(rng.gauss(0, SPREAD))
                played.extend(season(rng, len(SQUAD) + i, "forward", levels[-1], matches))
            return played, levels

        s = simulate(trial, rules())
        name = f"{guests} with {matches} each" if guests else "None"
        return [
            name,
            s["close, stable"],
            s["separated"],
            str(round(s["separated"] * RUNS)),
            s["right"],
            s["guest"],
        ]

    return (
        "thin_records · guests with one or four matches join ten regulars with 40 matches",
        [
            *("Guests", "Close", "Separated", "Count", "Separated leader truly best"),
            "A guest is separated",
        ],
        [partial(row, *case) for case in ((0, 0), (1, 1), (3, 1), (3, 4))],
    )


def controlling() -> Experiment:
    def row(away, known):
        def trial(rng):
            played = squad(rng, EQUAL, 24)
            own = []
            for a in played[:24]:
                less = {
                    n: r.model_copy(update={"value": r.value * (1 - away)})
                    for n, r in a.readings.items()
                }
                share = 1 - away if known else 1.0
                changes = {"readings": less, "share": share, "other_characters": {"passing": 30.0}}
                own.append(a.model_copy(update=changes))
            return own + played[24:], EQUAL

        s = simulate(trial, rules())
        return [pct(away), "yes" if known else "no", s["leads"], s["watched"]]

    cases = [(0.0, True), (0.05, False), (0.1, False), (0.2, False), (0.2, True)]
    return (
        "controlling · one of ten equals is on ANY (fair share 10%)",
        [
            "Match time spent controlling others",
            "Time known and removed",
            "They lead",
            "They are separated",
        ],
        [partial(row, *case) for case in cases],
    )


def roles() -> Experiment:
    def row(role):
        others = SQUAD.copy()
        others.remove(role)

        def trial(rng, hidden=False):
            levels = [1.0, *(rng.gauss(0, 0.25) for _ in others)]
            played = squad(rng, levels, 40, [role, *others])
            if hidden:
                lost = Reading(state="missing")
                played = [
                    a.model_copy(update={"readings": a.readings | {"defending": lost}})
                    if "defending" in a.readings
                    else a
                    for a in played
                ]
            return played, levels

        s, unread = (simulate(partial(trial, hidden=h), rules()) for h in (False, True))
        cells = [s["leads"], s["watched"], unread["not supported"]]
        return [role.capitalize(), *cells]

    return (
        "roles · one player at level 1.0 among nine who differ by 0.25",
        [
            "Role of the best player",
            "They lead",
            "They are separated",
            "Not supported if defending is unreadable",
        ],
        [partial(row, role) for role in ROLES],
    )


def slumps() -> Experiment:
    def row(length, below, weight):
        chosen = rules(slump_length=length, slump_below=below, slump_weight=weight)

        def average(shift):
            found = []
            for seed in range(RUNS):
                own = season(random.Random(seed), 0, "midfielder", 0.5, 40, shift=shift)
                found.append(resolve(own, chosen, []).players["synthetic-0"].merit)
            return fmean(found)

        steady = average(lambda n: 0.0)
        poor = average(lambda n: -0.9 if n % 4 == 0 else 0.3)
        slump = average(lambda n: -0.8 if n < 20 else 0.8)
        s = simulate(lambda rng: (squad(rng, EQUAL, lambda i: 10 if i % 2 else 40), EQUAL), chosen)
        name = f"{length} in a row below {below}, weight {weight}" if weight else "No slump rule"
        return [name, f"{poor - steady:+.2f}", f"{slump - steady:+.2f}", s["short"]]

    return (
        "slumps · change in merit against steady play with the same average",
        [
            "Rule",
            "Every fourth match poor",
            "20 poor matches, then 20 good ones",
            "Short records lead among equals",
        ],
        [partial(row, *c) for c in ((4, -0.5, 0), (4, -0.5, 1), (4, 0, 1), (8, 0, 1), (4, 0, 2))],
    )


def decisive() -> Experiment:
    def row(weight, limit):
        chosen = rules(decisive_weight=weight, context_limit=limit, shared_limit=limit)

        def hero(rng):
            heroic = season(rng, 0, "midfielder", 0, 40, shift=lambda n: 3.0 if n >= 37 else 0.0)
            better = season(rng, 1, "midfielder", 0.6, 40)
            played = with_(heroic + better, lambda a: a.order >= 37, importance=1.0)
            return played, [0.0, 0.6]

        def access(rng):
            played = squad(rng, EQUAL, 40, ["midfielder"] * 10)
            mine = lambda a: a.player == "synthetic-0" and a.order % 7 == 0  # noqa: E731
            # Separate fixtures so the same kickoff never has two sets of stakes.
            return [
                a.model_copy(update={"importance": 1.0, "match": f"synthetic-cup-{a.order}"})
                if mine(a)
                else a
                for a in played
            ], EQUAL

        name = "none" if limit == 9 else str(limit)
        return [
            str(weight),
            name,
            simulate(hero, chosen)["leads"],
            simulate(access, chosen)["leads"],
        ]

    cases = ((1, 0), (2, 0.1), (3, 0.1), (3, 0.3), (6, 0.3), (6, 9))
    return (
        "decisive · three heroic decisive matches against a better season",
        [
            "Weight",
            "Limit",
            "Hero leads the better player",
            "One of ten equals with six decisive matches leads (fair 10%)",
        ],
        [partial(row, *case) for case in cases],
    )


def extras() -> Experiment:
    def row(limit):
        chosen = rules(cover_limit=limit, achievement_limit=limit, shared_limit=2 * limit)

        def trial(rng, gap, occasions):
            own = season(rng, 0, "midfielder", 0, 40)
            for n in range(occasions):
                credit = tuple(
                    Extra(kind=kind, action=f"{kind} {n}", quality=0.9)
                    for kind in ("cover", "achievement")
                )
                own[n] = own[n].model_copy(update={"extras": credit})
            return own + season(rng, 1, "midfielder", gap, 40), [0.0, gap]

        cases = ((0.0, 1), (0.0, 8), (0.4, 1), (0.4, 8))
        found = [
            simulate(partial(trial, gap=gap, occasions=n), chosen)["leads"] for gap, n in cases
        ]
        return [str(limit), *found]

    return (
        "extras · how often a player with cover and achievement leads",
        [
            "Limit for each",
            "Equal rival, 1 occasion of each",
            "Equal rival, 8",
            "Rival better by 0.4, 1",
            "Rival better by 0.4, 8",
        ],
        [partial(row, limit) for limit in (0.0, 0.05, 0.1, 0.2)],
    )


def assumptions() -> Experiment:
    def heavy(rng: random.Random) -> float:
        return rng.gauss(0, 1) / sqrt(2 * rng.gammavariate(2, 0.5))  # Student t, 4 degrees.

    def seasons(name, matches, options):
        s = simulate(lambda rng: (squad(rng, TOP_TWO, matches, **options), TOP_TWO), rules())
        return [name, str(matches), s["separated"]]

    def unequal():
        """Stress pooling. The two leaders' within-session noise has twice the usual SD."""

        def trial(rng):
            played = [
                a
                for i, (role, level) in enumerate(zip(SQUAD, TOP_TWO, strict=True))
                for a in season(
                    rng, i, role, level, 24, draw=partial(rng_noise, sd=2 if i < 2 else 1)
                )
            ]
            return played, TOP_TWO

        def rng_noise(rng, sd):
            return rng.gauss(0, sd)

        return ["Two leaders with noisier matches", "24", simulate(trial, rules())["separated"]]

    def norms(error):
        """Each role's norms are off by 0.3 spreads. The two best play different roles."""
        order = ["defender", "forward", *SQUAD[2:]]
        wrong = 0
        for seed in range(RUNS):
            rng = random.Random(seed)
            chosen = {
                role: {
                    n: c
                    | {"expected": EXPECTED + rng.gauss(0, 0.3 * BETWEEN)}
                    | {"error": error * BETWEEN}
                    for n, c in components.items()
                }
                for role, components in BASE["roles"].items()
            }
            played = squad(rng, TOP_TWO, 40, order)
            wrong += resolve(played, rules(roles=chosen), []).outcome == "separated"
        return [
            f"Role norms off by 0.3, {'declared' if error else 'not declared'}",
            "40",
            wrong / RUNS,
        ]

    return (
        "assumptions · two level at the top, risk setting 10%",
        ["Case", "Matches each", "Someone wrongly separated"],
        [
            partial(seasons, "As assumed", 24, {}),
            partial(seasons, "As assumed", 60, {}),
            partial(seasons, "Extreme matches more common", 24, {"draw": heavy}),
            partial(seasons, "One match per session", 24, {"per_session": 1}),
            partial(seasons, "Eight matches per session", 24, {"per_session": 8}),
            unequal,
            partial(norms, 0.0),
            partial(norms, 0.3),
        ],
    )


EXPERIMENTS: dict[str, Callable[[], Experiment]] = {
    f.__name__: f
    for f in (
        *(awards, attendance, stopping, lost_records, gap_range, thin_records, controlling),
        *(roles, slumps, decisive, extras, assumptions),
    )
}


def run(name: str, row: int) -> list[object]:
    return EXPERIMENTS[name]()[2][row]()


def main() -> None:
    names = sys.argv[1:] or list(EXPERIMENTS)
    if unknown := set(names) - EXPERIMENTS.keys():
        sys.exit(f"unknown experiment: {', '.join(sorted(unknown))}")
    sys.stdout.reconfigure(encoding="utf-8")
    print(f"Seeds 0-{RUNS - 1} per scenario. Python {sys.version.split()[0]}.", flush=True)
    with ProcessPoolExecutor() as pool:
        waiting = {
            name: [pool.submit(run, name, i) for i in range(len(EXPERIMENTS[name]()[2]))]
            for name in names
        }
        for name, rows in waiting.items():
            title, columns, _ = EXPERIMENTS[name]()
            print(f"\n## {title}\n\n| {' | '.join(columns)} |\n|{'---|' * len(columns)}")
            for row in rows:
                cells = (pct(v) if isinstance(v, float) else v for v in row.result())
                print(f"| {' | '.join(cells)} |", flush=True)


if __name__ == "__main__":
    main()
