"""Calibrate the candidate method on invented seasons (Phase 3C). Results: docs/phase-3c.md.

Every number here is a scenario input. None is approved. Players are invented, and `synthetic-`
identifiers are all the method accepts. A level is how many spreads above the role's norm
someone plays on average. One match varies by 1 around it.

    uv run --frozen python scripts/synthetic_method.py [experiment ...]
"""

import random
import sys
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from functools import partial
from math import sqrt
from os import cpu_count
from statistics import NormalDist, fmean
from time import perf_counter
from types import SimpleNamespace

from app.judging import method
from app.judging.method import Appearance, Extra, Reading, Rules

RUNS = 1000  # Standard error of a percentage: at most 1.6 points.
EXPECTED, BETWEEN = 10, 5  # A typical count and its spread, for every statistic.
SPREAD = 0.5  # Between players' true levels.
SESSION = 0.3  # Share of variation that a session has in common.
DOMAINS = ("finishing", "creation", "progression", "possession", "defending", "goalkeeping")
# The candidate: every role has 6 for its core, shared if that is two domains. Supporting work
# has 2 and everything else 1.
CANDIDATE = {
    "forward": (3, 3, 1, 2, 1, 0),
    "midfielder": (1, 3, 3, 2, 2, 0),
    "defender": (1, 1, 2, 2, 6, 0),
    "goalkeeper": (0, 0, 1, 1, 0, 6),
}
CORE = {
    role: [n for n, w in zip(DOMAINS, ws, strict=True) if w > 2] for role, ws in CANDIDATE.items()
}
EQUAL_WEIGHTS = {role: tuple(int(w > 0) for w in ws) for role, ws in CANDIDATE.items()}
ROLE_ONLY = {role: tuple(w if w > 1 else 0 for w in ws) for role, ws in CANDIDATE.items()}
SQUAD = ["forward"] * 3 + ["midfielder"] * 4 + ["defender"] * 2 + ["goalkeeper"]
SETTINGS = {
    "name": "candidate",
    "status": "experimental",
    "match_cap": 3,
    "spell_length": 8,
    "spell_weight": 1,
    "decisive_weight": 1.5,
    "context_limit": 0.1,
    "cover_limit": 0.05,
    "achievement_limit": 0.05,
    "shared_limit": 0.15,
    "gap_low": -1,
    "gap_high": 1,
    "qualifying_error": 0.4,
    "wrong_leader_risk": 0.1,
}
RISK = SETTINGS["wrong_leader_risk"]
LOST = {"share": None, "readings": {}}
Season = list[Appearance]
Draw = Callable[[random.Random], float]


def composite(weights: Iterable[float], overlap: float = 0.0) -> float:
    """Spread of a weighted average of standardized statistics that correlate by `overlap`."""
    w = [abs(x) for x in weights if x]
    return sqrt((1 - overlap) * sum(x * x for x in w) + overlap * sum(w) ** 2) / sum(w)


def roles(weights=CANDIDATE, *, overlap=0.0, error=0.0, shift=None, unread=()) -> dict:
    return {
        role: {
            "spread": composite(ws, overlap),
            "error": error[role] if isinstance(error, dict) else error,
            "components": {
                name: {
                    "domain": name,
                    "family": name,
                    "weight": w,
                    "expected": EXPECTED + BETWEEN * composite(ws) * (shift or {}).get(role, 0.0),
                    "spread": BETWEEN,
                    "reliability": "unavailable" if name in unread else "validated",
                }
                for name, w in zip(DOMAINS, ws, strict=True)
                if w
            },
        }
        for role, ws in weights.items()
    }


def rules(**changes) -> Rules:
    return Rules.model_validate(SETTINGS | {"roles": roles()} | changes)


def gauss(rng: random.Random) -> float:
    return rng.gauss(0, 1)


def season(
    rng: random.Random,
    player: int,
    role: str,
    level: float,
    matches: int,
    per_session: int = 4,
    shift: Callable[[int], float] = lambda n: 0.0,
    draw: Draw = gauss,
    overlap: float = 0.0,
    share: float = 1.0,
    skill: dict[str, float] | None = None,
) -> Season:
    """Each match result has variance 1 around `level`, partly shared within a session.

    `skill` moves single domains by component spreads. Over a short `share` counts vary more.
    """
    found, mood = [], 0.0
    names = [(n, w) for n, w in zip(DOMAINS, CANDIDATE[role], strict=True) if w]
    unit = composite((w for _, w in names), overlap)
    for n in range(matches):
        if n % per_session == 0:
            mood = rng.gauss(0, 1)
        centre = (level + shift(n) + sqrt(SESSION) * mood) * unit
        common = sqrt(overlap) * rng.gauss(0, 1) if overlap else 0.0
        readings = {}
        for name, _ in names:
            own = common + sqrt(1 - overlap) * draw(rng)
            rate = centre + (skill or {}).get(name, 0.0) + sqrt((1 - SESSION) / share) * own
            readings[name] = Reading.model_construct(
                state="measured", value=share * (EXPECTED + BETWEEN * rate)
            )
        found.append(
            Appearance.model_construct(
                player=f"synthetic-{player}",
                match=f"synthetic-{n}",
                session=f"synthetic-{n // per_session}",
                order=n,
                role=role,
                share=share,
                own_pro_low=1.0,
                readings=readings,
                other_characters={},
                importance=0.0,
                recorded_before_kickoff=True,
                extras=(),
                revision=0,
            )
        )
    return found


def squad(
    rng: random.Random,
    truth: list[float],
    matches: Callable[[int], int] | int = 40,
    line_up: list[str] = SQUAD,
    **options,
) -> Season:
    count = matches if callable(matches) else lambda i: matches
    return [
        a
        for i, (role, level) in enumerate(zip(line_up, truth, strict=True))
        for a in season(rng, i, role, level, count(i), **options)
    ]


def with_(appearances: Season, chosen: Callable[[Appearance], bool], **changes) -> Season:
    return [a.model_copy(update=changes) if chosen(a) else a for a in appearances]


EQUAL = [0.0] * 10
TOP_TWO = [0.0, 0.0] + [-1.5] * 8  # A tied lead. Confirming either is a false separation.


def different(rng: random.Random) -> list[float]:
    return [rng.gauss(0, SPREAD) for _ in SQUAD]


def result(a: Appearance, chosen: Rules) -> float:
    """The actual role-weighted, capped result before the scenario hides a record."""
    value = method._match_result(a, chosen.roles[a.role], chosen.match_cap, None)
    assert value is not None
    return value


@dataclass
class Tally:
    """Counts over seasons, at one or several accepted risks."""

    runs: int
    count: Counter
    confirmed: dict[float, Counter]

    def share(self, name: str) -> float:
        return self.count[name] / self.runs

    def rate(self, risk: float, name: str = "all") -> float:
        return self.confirmed[risk][name] / self.runs

    def cell(self, risk: float = RISK) -> str:
        """Confirmed, and in brackets how often rightly."""
        return f"{pct(self.rate(risk))} ({pct(self.right(risk))})"

    def right(self, risk: float) -> float:
        found = self.confirmed[risk]
        return found["right"] / found["all"] if found["all"] else float("nan")


Trial = Callable[[random.Random], tuple[Season, list[float]]]  # Evidence and true levels.


def decide(played: Season, chosen: Rules) -> SimpleNamespace:
    """`resolve` without the copies and fingerprints that generated input does not need."""
    outcome, _, risks, leaders, _, players = method.judge(played, chosen)
    risk = min(1.0, sum(risks.values()))
    return SimpleNamespace(outcome=outcome, leaders=leaders, risk=risk, players=players)


def number(player: str) -> int:
    return int(player.removeprefix("synthetic-"))


def simulate(
    trial: Trial,
    chosen: Rules,
    watched: int = 0,
    risks: tuple[float, ...] = (RISK,),
    using: Callable[[Season, Rules], SimpleNamespace] = decide,
) -> Tally:
    """How the procedure ends. One estimated risk per season answers every accepted risk."""
    count, confirmed = Counter(), {risk: Counter() for risk in risks}
    for seed in range(RUNS):
        played, truth = trial(random.Random(seed))
        decision = using(played, chosen)
        count["undetermined"] += decision.outcome == "undetermined"
        if len(decision.leaders) != 1:
            continue
        leader = number(decision.leaders[0])
        best = truth[leader] == max(truth) and truth.count(max(truth)) == 1
        count.update(
            {"leads": leader == watched, "short": leader % 2, "best": best, played_role(leader): 1}
        )
        for risk, found in confirmed.items():
            if decision.outcome != "undetermined" and decision.risk <= risk:
                found.update(
                    {
                        "all": 1,
                        "right": best,
                        "watched": leader == watched,
                        "short": leader % 2,
                        "guest": leader >= len(SQUAD),
                    }
                )
    return Tally(RUNS, count, confirmed)


def played_role(player: int) -> str:
    return SQUAD[player] if player < len(SQUAD) else "guest"


def pct(value: float) -> str:
    return "none" if value != value else f"{100 * value:.1f}%"


# Experiments. Each gives a title, columns and one function per row, so rows run in parallel.

Row = Callable[[], list[object]]
Experiment = tuple[str, list[str], list[Row]]


def varied(matches: Callable[[int], int] | int, **options) -> Trial:
    def trial(rng):
        levels = different(rng)
        return squad(rng, levels, matches, **options), levels

    return trial


def fixed(truth: list[float], matches: Callable[[int], int] | int, **options) -> Trial:
    return lambda rng: (squad(rng, truth, matches, **options), truth)


def visited(guests: int, matches: int, regular: int = 40) -> Trial:
    """The regulars are drawn first, so that adding a guest never redraws them."""

    def trial(rng):
        levels = different(rng)
        played = squad(rng, levels, regular)
        for i in range(guests):
            levels.append(rng.gauss(0, SPREAD))
            played.extend(season(rng, len(SQUAD) + i, "forward", levels[-1], matches))
        return played, levels

    return trial


def uneven(i: int) -> int:
    return 10 if i % 2 else 40


def noisy_leaders(rng: random.Random) -> tuple[Season, list[float]]:
    """The two level leaders vary twice as much within a session as everyone else."""
    return [
        a
        for i, (role, level) in enumerate(zip(SQUAD, TOP_TWO, strict=True))
        for a in season(
            rng, i, role, level, 24, draw=lambda rng, sd=2 if i < 2 else 1: rng.gauss(0, sd)
        )
    ], TOP_TWO


def confidence() -> Experiment:
    risks = (0.05, 0.1, 0.2, 0.3, 0.5)

    def row(name, trial, matches):
        s = simulate(trial, rules(), risks=risks)
        cells = [
            pct(s.rate(r)) + ("" if name.startswith("Two") else f" ({pct(s.right(r))})")
            for r in risks
        ]
        return [name, str(matches), s.share("best") if name == "Different" else "", *cells]

    cases = [("Different", varied(n), n) for n in (8, 16, 24, 60, 100)]
    cases += [("Two level at the top", fixed(TOP_TWO, n), n) for n in (8, 24, 60)]
    return (
        "confidence · how often is a leader confirmed, and in brackets how often rightly",
        ["Players", "Matches each", "Shown leader truly best", *(f"Risk {r:.0%}" for r in risks)],
        [partial(row, *case) for case in cases],
    )


def pooled(played: Season, chosen: Rules, together: bool) -> SimpleNamespace:
    """The simpler rules. Noise is the same for all, and version 2 tested each rival alone."""
    windows = defaultdict(list)
    for a in played:
        windows[a.player].append(a)
    players, _ = method._assess(windows, chosen)
    own = {p: method._readable(w, chosen) for p, w in windows.items()}
    within, between = method._noise(own)
    spreads = {}
    for p, results in own.items():
        time, sessions, chance = sum(r.time for r in results), Counter(), 0.0
        for r, extra in zip(results, method._spell_influence(results, chosen), strict=True):
            influence = r.time / time + extra
            sessions[r.source.session] += influence
            chance += within * influence**2 / r.time
        chance += between * sum(x * x for x in sessions.values())
        spreads[p] = method._Spread(chance, {})
    leader = max(players, key=lambda p: players[p].merit)
    if together:
        risk = sum(method._risks(leader, players, spreads, chosen).values())
    else:
        risk = 2 * max(
            NormalDist(
                players[leader].merit - players[p].merit,
                sqrt(spreads[leader].chance + spreads[p].chance),
            ).cdf(0)
            for p in players
            if p != leader
        )
    return SimpleNamespace(outcome="", leaders=(leader,), risk=risk)


def rivals() -> Experiment:
    def row(name, trial, tied):
        cells = []
        for using in (partial(pooled, together=False), partial(pooled, together=True), decide):
            s = simulate(trial, rules(), using=using)
            cells.append(pct(s.rate(RISK)) + ("" if tied else f" ({pct(s.right(RISK))})"))
        return [name, *cells]

    cases = (
        ("Different, 24 matches each", varied(24), False),
        ("Different, half with 10 and half with 40", varied(uneven), False),
        ("Different, 40 each, and 3 guests with 1", visited(3, 1), False),
        ("Two level at the top, 24 each", fixed(TOP_TWO, 24), True),
        ("Same, and both vary twice as much", noisy_leaders, True),
    )
    return (
        "rivals · confirmed at risk 10% under three rules, and in brackets how often rightly",
        [
            "Players",
            "Each rival alone (version 2)",
            "All rivals, everyone equally variable",
            "Candidate",
        ],
        [partial(row, *case) for case in cases],
    )


def stopper(least: int, chosen: Rules) -> Trial:
    def trial(rng):
        played = squad(rng, EQUAL)
        own = played[:40]
        for n in range(least, 40, 4):
            if fmean(result(a, chosen) for a in own[:n]) > 0.5:
                return own[:n] + played[40:], EQUAL
        return played, EQUAL

    return trial


def qualifying() -> Experiment:
    def row(limit):
        chosen = rules(qualifying_error=limit)
        guests = simulate(visited(3, 1, 24), chosen)
        month, full = (simulate(varied(n), chosen) for n in (8, 24))
        stops = simulate(stopper(4, chosen), chosen)
        return [
            "none" if limit > 9 else str(limit),
            guests.share("guest"),
            guests.rate(RISK),
            *(f"{pct(s.share('undetermined'))} / {s.cell()}" for s in (month, full)),
            stops.share("leads"),
            stops.rate(RISK, "watched"),
        ]

    return (
        "qualifying · the largest error that still allows leading",
        [
            "Limit",
            "One of 3 guests with 1 match is shown as leader",
            "Anyone confirmed beside them",
            "8 matches each: undetermined / confirmed (rightly)",
            "24 matches each: undetermined / confirmed (rightly)",
            "One of ten equals who stops after a strong run leads",
            "They are confirmed",
        ],
        [partial(row, limit) for limit in (0.3, 0.35, 0.4, 0.5, 99)],
    )


def sufficiency() -> Experiment:
    def row(matches, per_session):
        qualified = 0
        for seed in range(RUNS):
            played, _ = varied(matches, per_session=per_session)(random.Random(seed))
            players = decide(played, rules()).players.values()
            qualified += sum(a.standing == "qualified" for a in players)
        return [str(matches), str(per_session), qualified / RUNS / len(SQUAD)]

    cases = ((8, 4), (8, 2), (8, 1), (12, 4), (12, 2), (16, 8), (16, 4), (20, 4), (24, 4))
    return (
        "sufficiency · who has enough evidence to lead at the candidate's limit",
        ["Matches each", "Matches per session", "Qualified"],
        [partial(row, *case) for case in cases],
    )


def opportunity() -> Experiment:
    def row(name, trial, name_of, fair):
        s = simulate(trial, rules())
        return [name, fair, s.share(name_of), s.rate(RISK), s.rate(RISK, watched(name_of))]

    def watched(name):
        return "short" if name == "short" else "watched"

    def brief(rng):
        played = squad(rng, EQUAL, 24)
        return season(rng, 0, "forward", 0.0, 24, share=0.25) + played[24:], EQUAL

    best = Counter()
    for seed in range(RUNS):
        levels = different(random.Random(seed))
        best[levels.index(max(levels)) % 2] += 1
    cases = (
        ("Equal, half with 10 matches and half with 40", fixed(EQUAL, uneven), "short", 0.5),
        ("Different, same split", varied(uneven), "short", best[1] / RUNS),
        ("Equal, half with 24 and half with 60", fixed(EQUAL, more), "short", 0.5),
        ("Equal, one plays a quarter of each of 24 matches", brief, "leads", 0.1),
    )
    return (
        "opportunity · who leads when some play less",
        ["Players", "Fair share", "They lead", "Anyone confirmed", "They are confirmed"],
        [partial(row, *case) for case in cases],
    )


def more(i: int) -> int:
    return 24 if i % 2 else 60


SCHEMES = {
    "Equal weights": EQUAL_WEIGHTS,
    "Role's own work only": ROLE_ONLY,
    "3 for each core domain": {
        role: tuple(min(w, 3) for w in ws) for role, ws in CANDIDATE.items()
    },
    "Candidate, 6 for the core": CANDIDATE,
}


def weights() -> Experiment:
    def row(name):
        chosen = rules(roles=roles(SCHEMES[name]))

        def specialist(rng, role, matches=24):
            line_up = SQUAD.copy()
            line_up.remove(role)
            core = dict.fromkeys(CORE[role], 1 / sqrt(len(CORE[role])))  # Equally rare in all.
            levels = [rng.gauss(0, 0.25) for _ in line_up]
            star = season(rng, 0, role, 0.0, matches, skill=core)
            rest = [
                a
                for i, (r, level) in enumerate(zip(line_up, levels, strict=True), 1)
                for a in season(rng, i, r, level, matches)
            ]
            return star + rest, [1.0, *levels]

        def profile(rng):
            """Everyone is better at some work than at other work."""
            played = []
            for i, role in enumerate(SQUAD):
                skill = {n: rng.gauss(0, 0.5) for n in DOMAINS}
                played += season(rng, i, role, 0.0, 24, skill=skill)
            return played, EQUAL

        same = 0
        for seed in range(RUNS // 2):
            played, _ = profile(random.Random(seed))
            lead = [decide(played, r).leaders for r in (chosen, rules())]
            same += lead[0] == lead[1]
        stars = [simulate(partial(specialist, role=r), chosen).share("leads") for r in SQUAD_ROLES]
        ws = SCHEMES[name]["defender"]
        gain = ws[1] / sum(ws) / composite(ws)
        return [name, *stars, f"{gain:+.2f}", same / (RUNS // 2)]

    return (
        "weights · someone equally exceptional at the core work of their role, among nine others",
        [
            "Weights",
            *(f"{role.capitalize()} leads" for role in SQUAD_ROLES),
            "Merit a defender gains from one spread of creation",
            "Same leader as the candidate, mixed skills",
        ],
        [partial(row, name) for name in SCHEMES],
    )


SQUAD_ROLES = tuple(CANDIDATE)


def overlap() -> Experiment:
    def row(amount, known):
        chosen = rules(roles=roles(overlap=amount if known else 0.0))
        s = simulate(fixed(EQUAL, 24, overlap=amount), chosen)
        per_place = [s.share(r) / SQUAD.count(r) for r in SQUAD_ROLES]
        return [str(amount), "measured" if known else "assumed independent", *per_place]

    cases = ((0.0, True), (0.2, False), (0.2, True), (0.4, False), (0.4, True))

    return (
        "overlap · equal players whose statistics rise together (fair share 10% per place)",
        ["Correlation", "Spread of the role", *(r.capitalize() for r in SQUAD_ROLES)],
        [partial(row, *c) for c in cases],
    )


CONTEXT = 0.3  # How far the club's own style moves what a role can be expected to do.
SEEN = {"forward": 20, "midfielder": 22, "defender": 5, "goalkeeper": 1}  # Per ten matches.


def norms() -> Experiment:
    def row(name, matches, declared=True):
        people = {role: n * matches / 10 for role, n in SEEN.items()}

        def decide_with(line_up, truth):
            def judge(seed):
                rng = random.Random(seed)
                levels = truth or different(rng)
                style = {role: rng.gauss(0, CONTEXT) for role in SQUAD_ROLES}
                moved = [x + style[r] for x, r in zip(levels, line_up, strict=True)]
                expected, error = {}, {}
                for role in SQUAD_ROLES:
                    own = [i for i, r in enumerate(line_up) if r == role]
                    others = sqrt((SPREAD**2 + 1) / people[role])
                    club = (
                        fmean(moved[i] for i in own) + rng.gauss(0, sqrt(1.9 / 24 / len(own))),
                        sqrt((SPREAD**2 + 1.9 / 24) / len(own)),
                    )
                    outside = (rng.gauss(0, others), sqrt(CONTEXT**2 + others**2))
                    chosen = {"Club": [club], "Others": [outside], "Both": [club, outside]}[name]
                    expected[role], error[role] = method.benchmark(chosen)
                played = squad(rng, moved, 24, line_up)
                changed = roles(shift=expected, error=error if declared else 0.0)
                return decide(played, rules(roles=changed)), levels

            return judge

        found = Counter()
        tied = decide_with(["defender", "forward", *SQUAD[1:4], *SQUAD[4:7], *SQUAD[8:]], TOP_TWO)
        plain = decide_with(SQUAD, None)
        for seed in range(RUNS):
            found["false"] += tied(seed)[0].outcome == "confirmed"
            decision, levels = plain(seed)
            right = [number(p) for p in decision.leaders] == [levels.index(max(levels))]
            found["best"] += right
            found["confirmed"] += decision.outcome == "confirmed"
            found["right"] += right and decision.outcome == "confirmed"
            found["keeper"] += decision.leaders == (f"synthetic-{len(SQUAD) - 1}",)
        shares = {k: v / RUNS for k, v in found.items()}
        shares = defaultdict(float, shares)
        right = shares["right"] / shares["confirmed"] if shares["confirmed"] else float("nan")
        return [
            name + ("" if declared else ", error ignored"),
            str(matches),
            shares["best"],
            shares["keeper"],
            f"{pct(shares['confirmed'])} ({pct(right)})",
            shares["false"],
        ]

    cases = [("Club", 10), ("Others", 10), ("Both", 10), ("Others", 100), ("Both", 100)]
    return (
        "norms · where the expectation of a role comes from, 24 matches each",
        [
            "Source",
            "Matches of others seen",
            "Shown leader truly best",
            "The one keeper leads (fair 10%)",
            "Confirmed (rightly)",
            "Two level in different roles: confirmed",
        ],
        [*(partial(row, *case) for case in cases), partial(row, "Both", 100, False)],
    )


def lose(count: int, weakest: bool, trace: str, truth=TOP_TWO) -> Trial:
    """One of two level leaders loses matches. A trace marks them for that player or for all."""
    chosen = rules()

    def trial(rng):
        played = squad(rng, truth, 24)
        own = played[:24]
        order = sorted(own, key=lambda a: result(a, chosen)) if weakest else rng.sample(own, 24)
        gone = {a.order for a in order[:count]}
        kept = [a for a in played if a not in own or a.order not in gone]
        lost = [
            a.model_copy(update=LOST | {"player": f"synthetic-{i}"})
            for a in own
            if a.order in gone
            for i in range(len(SQUAD) if trace == "all" else 1)
        ]
        if trace == "all":  # Nobody knows who played, so everyone else may have a match more.
            lost = [
                a.model_copy(update={"match": f"synthetic-x{a.order}", "order": 100 + a.order})
                for a in lost
            ]
        return kept + (lost if trace != "none" else []), truth

    return trial


def losses() -> Experiment:
    def row(name, count, weakest, trace, reach):
        s = simulate(lose(count, weakest, trace), rules(gap_low=-reach, gap_high=reach))
        cells = [s.share("leads"), s.share("undetermined"), s.rate(RISK), s.rate(RISK, "watched")]
        return [
            name,
            {"own": "visible", "none": "no trace", "all": "known, not whose"}[trace]
            if count
            else "",
            f"±{reach}",
            *cells,
        ]

    cases = [("Nothing", 0, False, "own", 1)]
    cases += [("3 at random", 3, False, "own", r) for r in (0.5, 1, 1.5)]
    cases += [("3 weakest", 3, True, "own", 1), ("8 weakest", 8, True, "own", 0.5)]
    cases += [("8 weakest", 8, True, "own", 1)]
    cases += [("8 weakest", 8, True, "none", 1), ("8 weakest", 8, True, "all", 1)]
    return (
        "losses · one of two level leaders loses some of 24 matches",
        [
            "They lose",
            "Loss",
            "Plausible range",
            "They lead",
            "Undetermined",
            "Anyone confirmed",
            "They are confirmed",
        ],
        [partial(row, *case) for case in cases],
    )


def coverage() -> Experiment:
    def row(name, unread, extra=0):
        table = roles(unread=unread)
        if extra:
            for role in table.values():
                role["components"]["off_ball"] = {
                    "domain": "off_ball",
                    "family": "off_ball",
                    "weight": extra,
                    "expected": EXPECTED,
                    "spread": BETWEEN,
                    "reliability": "unavailable",
                }
        s = simulate(varied(60), rules(roles=table))
        share = [
            sum(c["weight"] for c in r["components"].values() if c["reliability"] != "validated")
            / sum(c["weight"] for c in r["components"].values())
            for r in table.values()
        ]
        cells = [f"{100 * min(share):.0f} to {100 * max(share):.0f}%", s.share("best")]
        return [
            name,
            *cells,
            s.share("undetermined"),
            s.cell(),
        ]

    return (
        "coverage · part of the work is not validated, 60 matches each",
        [
            "Not validated",
            "Share of a role's weight",
            "Shown leader truly best",
            "Undetermined",
            "Confirmed (rightly)",
        ],
        [
            partial(row, "Nothing", ()),
            partial(row, "Off-ball work, given weight 1", (), 1),
            partial(row, "Possession", ("possession",)),
            partial(row, "Defending", ("defending",)),
            partial(row, "Goalkeeping", ("goalkeeping",)),
            partial(row, "Defending, goalkeeping and possession", DOMAINS[3:]),
        ],
    )


def consistency() -> Experiment:
    def row(length, weight):
        chosen = rules(spell_length=length, spell_weight=weight)

        def average(shift, matches=40):
            found = []
            for seed in range(RUNS):
                own = season(random.Random(seed), 0, "midfielder", 0.5, matches, shift=shift)
                found.append(decide(own, chosen).players["synthetic-0"].merit)
            return fmean(found)

        steady = average(lambda n: 0.0)
        cases = (
            lambda n: -0.9 if n % 4 == 0 else 0.3,
            lambda n: -0.8 if n < 20 else 0.8,
            lambda n: 0.8 if n < 20 else -0.8,
        )
        changes = [f"{average(shift) - steady:+.2f}" for shift in cases]
        tied, best = simulate(fixed(TOP_TWO, 24), chosen), simulate(varied(24), chosen)
        name = f"Spells of {length}, weight {weight}" if weight else "Average alone"
        return [name, *changes, tied.rate(RISK), best.share("best"), best.cell()]

    return (
        "consistency · change in merit against steady play with the same average of 0.5",
        [
            "Rule",
            "Every fourth match poor",
            "20 poor matches, then 20 good",
            "20 good, then 20 poor",
            "Two level at the top: confirmed",
            "Shown leader truly best, 24 matches",
            "Confirmed (rightly)",
        ],
        [partial(row, *c) for c in ((8, 0), (4, 1), (8, 1), (12, 1), (8, 2))],
    )


def influence() -> Experiment:
    def row(context, extra, shared, decisive=1.5):
        chosen = rules(
            context_limit=context,
            cover_limit=extra,
            achievement_limit=extra,
            shared_limit=shared,
            decisive_weight=decisive,
        )

        def trial(rng, gap):
            """Everything favors player 0: strong decisive matches, cover and achievement."""
            own = season(rng, 0, "midfielder", 0, 40, shift=lambda n: 1.4 if n % 8 == 0 else -0.2)
            for n in range(0, 40, 8):
                credit = tuple(
                    Extra(kind=kind, action=f"{kind} {n}", quality=1.0)
                    for kind in ("cover", "achievement")
                )
                own[n] = own[n].model_copy(update={"extras": credit})
            rest = season(rng, 1, "midfielder", gap, 40)
            played = with_(own + rest, lambda a: a.order % 8 == 0, importance=1.0)
            return played, [0.0, gap]

        found = [simulate(partial(trial, gap=g), chosen).share("leads") for g in (0, 0.25, 0.5, 1)]
        return [str(context), str(extra), str(shared), str(decisive), *found]

    return (
        "influence · how often someone with every secondary credit leads one rival",
        [
            "Context limit",
            "Cover and achievement, each",
            "All together",
            "Decisive weight",
            "Equal rival",
            "Rival better by 0.25",
            "By 0.5",
            "By 1.0",
        ],
        [
            partial(row, *case)
            for case in (
                (0, 0, 0),
                (0.05, 0.025, 0.075),
                (0.1, 0.05, 0.15),
                (0.1, 0.05, 0.15, 3),
                (0.1, 0.1, 0.3),
                (0.2, 0.1, 0.4),
                (0.3, 0.2, 0.7, 3),
            )
        ],
    )


def controlling() -> Experiment:
    def row(away, least):
        def trial(rng):
            levels = [1.0, *(rng.gauss(0, 0.25) for _ in SQUAD[1:])]
            played = squad(rng, levels)
            own = []
            for a in played[:40]:
                less = {
                    n: Reading.model_construct(state="measured", value=r.value * (1 - away))
                    for n, r in a.readings.items()
                }
                own.append(a.model_copy(update={"readings": less, "own_pro_low": least}))
            return own + played[40:], levels

        s = simulate(trial, rules())
        others = s.rate(RISK) - s.rate(RISK, "watched")
        return [
            pct(away),
            pct(1 - least),
            s.share("leads"),
            s.rate(RISK, "watched"),
            others,
            s.share("undetermined"),
        ]

    cases = ((0.0, 1), (0.1, 1), (0.2, 1), (0.1, 0.9), (0.2, 0.8), (0.0, 0.8))
    return (
        "controlling · the best of ten players is on ANY",
        [
            "Own-pro actions lost",
            "Loss treated as plausible",
            "They lead",
            "They are confirmed",
            "Someone else is confirmed",
            "Undetermined",
        ],
        [partial(row, *case) for case in cases],
    )


def assumptions() -> Experiment:
    def heavy(rng: random.Random) -> float:
        return rng.gauss(0, 1) / sqrt(2 * rng.gammavariate(2, 0.5))  # Student t, 4 degrees.

    def row(name, options, spread=SPREAD):
        def wide(rng):
            levels = [rng.gauss(0, spread) for _ in SQUAD]
            return squad(rng, levels, 24, **options), levels

        tied, s = simulate(fixed(TOP_TWO, 24, **options), rules()), simulate(wide, rules())
        return [
            name,
            tied.rate(RISK),
            s.share("best"),
            s.cell(),
        ]

    return (
        "assumptions · what if the invented seasons are different, 24 matches each",
        [
            "Case",
            "Two level at the top: confirmed",
            "Shown leader truly best",
            "Confirmed (rightly)",
        ],
        [
            partial(row, "As assumed", {}),
            partial(row, "Extreme matches more common", {"draw": heavy}),
            partial(row, "One match per session", {"per_session": 1}),
            partial(row, "Eight matches per session", {"per_session": 8}),
            partial(row, "Players differ half as much", {}, 0.25),
            partial(row, "Players differ twice as much", {}, 1.0),
        ],
    )


EXPERIMENTS: dict[str, Callable[[], Experiment]] = {
    f.__name__: f
    for f in (
        *(confidence, rivals, qualifying, sufficiency, opportunity, weights, overlap, norms),
        *(losses, coverage, consistency, influence, controlling, assumptions),
    )
}


def run(name: str, row: int) -> tuple[list[object], float]:
    start = perf_counter()
    return EXPERIMENTS[name]()[2][row](), perf_counter() - start


def main() -> None:
    names = sys.argv[1:] or list(EXPERIMENTS)
    if unknown := set(names) - EXPERIMENTS.keys():
        sys.exit(f"unknown experiment: {', '.join(sorted(unknown))}")
    sys.stdout.reconfigure(encoding="utf-8")
    print(f"Seeds 0-{RUNS - 1} per scenario. Python {sys.version.split()[0]}.", flush=True)
    with ProcessPoolExecutor(max(1, (cpu_count() or 2) - 2)) as pool:
        waiting = {
            name: [pool.submit(run, name, i) for i in range(len(EXPERIMENTS[name]()[2]))]
            for name in names
        }
        for name, rows in waiting.items():
            title, columns, _ = EXPERIMENTS[name]()
            print(f"\n## {title}\n\n| {' | '.join(columns)} |\n|{'---|' * len(columns)}")
            slowest = 0.0
            for row in rows:
                cells, seconds = row.result()
                slowest = max(slowest, seconds)
                cells = (pct(v) if isinstance(v, float) else v for v in cells)
                print(f"| {' | '.join(cells)} |", flush=True)
            print(f"{name}: slowest row {slowest:.0f} s", file=sys.stderr, flush=True)


if __name__ == "__main__":
    main()
