"""Calibrate the candidate method on invented windows (Phase 3C). Results: docs/phase-3c.md.

Each window is invented twice. First what everyone really did, match by match, which decides who
truly had the best window. Then a flawed record of it, which is all the method sees. A strong or
poor month is part of the truth, not noise. Only the record can be wrong.

Every number here is a scenario input. None is approved. A level is how many spreads above the
role's norm someone plays on average. One match varies by 1 around it.

    uv run --frozen python scripts/synthetic_method.py [experiment ...]
"""

import random
import sys
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable, Sequence
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, field, replace
from functools import partial
from math import exp, fsum, hypot, inf, sqrt
from os import cpu_count
from statistics import NormalDist, fmean
from time import perf_counter

from app.judging import method
from app.judging.method import Appearance, Extra, Reading, Rules, Verdict

RUNS = 1000
TUNING, HELD_OUT = 50_000, 100_000  # First seeds. Limits are set on one set and tested on another.
EXPECTED, BETWEEN = 10, 5  # A typical count and its spread, for every statistic.
SPREAD = 0.5  # Between people's levels.
SESSION = 0.3  # Share of real variation that a session has in common.
MATCH_ERROR, SESSION_ERROR = 0.5, 0.25  # Of the record, in role spreads.
CLEAR = 0.3  # Someone who truly led by this much is a case the method should resolve.
STRICT, LOOSE = 1.645, 1.282  # Two-sided 10% and 20% of the normal distribution.
DOMAINS = ("finishing", "creation", "progression", "possession", "defending", "goalkeeping")
# One illustrative table: 6 for a role's core, shared if that is two domains, 2 for supporting
# work and 1 for the rest. `positions` tests it against weights it does not know.
WEIGHTS = {
    "forward": (3, 3, 1, 2, 1, 0),
    "midfielder": (1, 3, 3, 2, 2, 0),
    "defender": (1, 1, 2, 2, 6, 0),
    "goalkeeper": (0, 0, 1, 1, 0, 6),
}
ROLES = tuple(WEIGHTS)
SQUAD = ["forward"] * 3 + ["midfielder"] * 4 + ["defender"] * 2 + ["goalkeeper"]
SETTINGS = {
    "name": "scenario",
    "status": "experimental",
    "match_cap": 3,
    "decisive_weight": 1.5,
    "context_limit": 0.1,
    "cover_limit": 0.05,
    "achievement_limit": 0.05,
    "shared_limit": 0.15,
    "gap_low": -1,
    "gap_high": 1,
    "own_pro_low": 0.8,
    "unmeasured": {"off-ball work": 0.05},
    "session_share": SESSION,
    "least_information": 6,
    "least_coverage": 0.75,
    "match_error": MATCH_ERROR,
    "session_error": SESSION_ERROR,
    "margin": STRICT,
}
LOST = {"share": None, "readings": {}}


def composite(weights: Iterable[float], overlap: float = 0.0) -> float:
    """Spread of a weighted average of standardized statistics that correlate by `overlap`."""
    w = [abs(x) for x in weights if x]
    return sqrt((1 - overlap) * sum(x * x for x in w) + overlap * sum(w) ** 2) / sum(w)


def roles(weights=WEIGHTS, *, error=0.0, spread_error=0.0, unread=()) -> dict:
    return {
        role: {
            "spread": composite(ws),
            "error": error[role] if isinstance(error, dict) else error,
            "spread_error": spread_error,
            "reference": [],
            "components": {
                name: {
                    "domain": name,
                    "family": name,
                    "weight": w,
                    "expected": EXPECTED,
                    "spread": BETWEEN,
                    "reliability": "unavailable" if name in unread else "validated",
                    "confirmed_for": ["own", "any"],
                }
                for name, w in zip(DOMAINS, ws, strict=True)
                if w
            },
        }
        for role, ws in weights.items()
    }


def rules(**changes) -> Rules:
    return Rules.model_validate(SETTINGS | {"roles": roles()} | changes)


# Windows.


def gauss(rng: random.Random) -> float:
    return rng.gauss(0, 1)


@dataclass
class World:
    """How a window comes about. The defaults are the base case of every experiment."""

    matches: Callable[[int], int] | int = 24
    per_session: int = 4
    line_up: Sequence[str] = tuple(SQUAD)
    share: Callable[[int], float] = lambda i: 1.0
    form: Callable[[int, int], float] = lambda i, n: 0.0  # By person and match.
    draw: Callable[[random.Random], float] = gauss
    twins: float | None = None  # The first two really did the same, except for this much.
    swapped: float = 0.0  # Correlation of their errors. Below 0, one's gain is the other's loss.
    noise: float = 1.0  # Real errors of the record, against the declared ones.
    skills: Callable[[random.Random, int], dict[str, float]] = lambda rng, i: {}
    # How far a role's expectation is off, by role. Everyone in a role shares it.
    off: Callable[[random.Random], dict[str, float]] = lambda rng: {}
    football: bool = False  # Value play by weights the method does not know, and hidden work.
    overlap: float = 0.0  # How far all work of a match rises and falls together.
    switching: bool = False  # Outfield players change roles every other session.
    padding: float = 0.0  # Safe passes that inflate the first person's record and help nobody.


@dataclass
class Window:
    played: list[Appearance]
    truth: list[float]  # Average real result of each person over the matches they played.
    real: list[list[float]] = field(default_factory=list)  # By person and match.


def value(z: Sequence[float], weights: Sequence[float]) -> float:
    used = [(x, w) for x, w in zip(z, weights, strict=True) if w]
    score = fsum(x * w for x, w in used) / fsum(w for _, w in used) / composite(weights)
    return max(-SETTINGS["match_cap"], min(SETTINGS["match_cap"], score))


def valued(rng: random.Random, world: World) -> dict[str, tuple[float, ...]]:
    """What each kind of work is really worth. The last entry is work nobody records.

    The unknown weights do not start from the tested table. All work counts, a role's core
    counts more by a factor nobody knows, and a keeper's passes and tackles count unseen.
    """
    if not world.football:
        return {role: (*ws, 0) for role, ws in WEIGHTS.items()}
    found = {}
    for role, ws in WEIGHTS.items():
        core = rng.uniform(1, 8)
        found[role] = tuple(
            exp(rng.gauss(0, 0.5)) * (core if w > 2 else 1) if w or role == "goalkeeper" else 0
            for w in (*ws, 1)
        )
    return found


def invent(rng: random.Random, levels: Sequence[float], world: World) -> Window:
    worth, off = valued(rng, world), world.off(rng)
    names = (*DOMAINS, "off_ball")
    played, real, errors, first = [], [], [], []
    for i, (level, usual) in enumerate(zip(levels, world.line_up, strict=True)):
        skill, share = world.skills(rng, i), world.share(i)
        count = world.matches(i) if callable(world.matches) else world.matches
        lined_up = [
            ROLES[(ROLES.index(usual) + 1) % 3]
            if world.switching and usual != "goalkeeper" and n // world.per_session % 2
            else usual
            for n in range(count)
        ]
        alone = sqrt((1 - SESSION) / share)
        did, wrong = [], []
        for n, role in enumerate(lined_up):
            unit = composite(WEIGHTS[role])
            if n % world.per_session == 0:
                mood, slip = rng.gauss(0, sqrt(SESSION)), rng.gauss(0, SESSION_ERROR)
            centre = (level + world.form(i, n) + mood) * unit
            if world.overlap:  # Of the match's own variation, this much is common to all work.
                centre += alone * unit * sqrt(world.overlap) * rng.gauss(0, 1)
            did.append(
                [
                    centre
                    + skill.get(name, 0.0)
                    + alone * sqrt(1 - world.overlap) * world.draw(rng)
                    for name in names
                ]
            )
            wrong.append([slip * unit + rng.gauss(0, MATCH_ERROR / sqrt(share)) for _ in DOMAINS])
        if i == 1 and world.twins is not None:
            did = [
                [x - world.twins * composite(WEIGHTS[role]) for x in z]
                for z, role in zip(first, lined_up, strict=True)
            ]
            kept = sqrt(1 - world.swapped**2)
            wrong = [
                [world.swapped * a + kept * b for a, b in zip(x, y, strict=True)]
                for x, y in zip(errors[0], wrong, strict=True)
            ]
        first = first or did
        errors.append(wrong)
        real.append([value(z, worth[role]) for z, role in zip(did, lined_up, strict=True)])
        for n, (z, e, role) in enumerate(zip(did, wrong, lined_up, strict=True)):
            shift = off.get(role, 0.0) * composite(WEIGHTS[role])
            readings = {}
            for d, name in enumerate(DOMAINS):
                if WEIGHTS[role][d]:
                    seen = z[d] + world.noise * e[d] + shift
                    if i == 0 and name in ("progression", "possession"):
                        seen += world.padding
                    readings[name] = Reading.model_construct(
                        state="measured", value=share * (EXPECTED + BETWEEN * seen)
                    )
            played.append(appearance(i, n, role, share, world.per_session, readings))
    return Window(played, [fmean(r) for r in real], real)


def appearance(i: int, n: int, role: str, share: float, per_session: int, readings) -> Appearance:
    return Appearance.model_construct(
        player=f"synthetic-{i}",
        match=f"synthetic-{n}",
        session=f"synthetic-{n // per_session}",
        order=n,
        role=role,
        share=share,
        controller="own",
        readings=readings,
        other_characters={},
        importance=0.0,
        recorded_before_kickoff=True,
        extras=(),
        revision=0,
    )


BASE = World()
EQUAL = [0.0] * 10
TOP_TWO = [0.0, 0.0] + [-1.5] * 8
Trial = Callable[[random.Random], Window]


def varied(world: World = BASE, spread: float = SPREAD) -> Trial:
    return lambda rng: invent(rng, [rng.gauss(0, spread) for _ in world.line_up], world)


def fixed(levels: Sequence[float], world: World = BASE) -> Trial:
    return lambda rng: invent(rng, levels, world)


def twins(ahead: float = 0.0, world: World = BASE) -> Trial:
    """Two who really did the same, or almost. Confirming the wrong one is a false award."""
    return fixed(TOP_TWO, replace(world, twins=ahead))


# Outcomes.


def number(player: str) -> int:
    return int(player.removeprefix("synthetic-"))


def strength(verdict: Verdict, players, margin: float) -> float:
    """The largest margin at which the verdict would still be confirmed."""
    if verdict.outcome == "undetermined" or not verdict.leads:
        return -inf
    if players[verdict.leaders[0]].standing != "qualified":
        return -inf
    return min(
        margin * lead.worst / lead.needed if lead.needed else inf for lead in verdict.leads.values()
    )


@dataclass
class Tally:
    count: Counter
    runs: int

    def __getitem__(self, name: str) -> float:
        return self.count[name] / self.runs

    def wrong(self, margin: float = STRICT) -> str:
        return interval(self.count["wrong", margin], self.count["confirmed", margin])


def interval(found: int, of: int) -> str:
    """How many of how many, and the 95% interval of the rate (Wilson)."""
    if not of:
        return "0 of 0"
    z, p = 1.96, found / of
    centre, half = p + z * z / (2 * of), z * sqrt(p * (1 - p) / of + z * z / (4 * of * of))
    low, high = ((centre + s * half) / (1 + z * z / of) for s in (-1, 1))
    return f"{found} of {of} ({100 * max(0.0, low):.1f} to {100 * high:.1f}%)"


def simulate(
    trial: Trial, chosen: Rules, *, watched: int = 0, first: int = HELD_OUT, complete: bool = True
) -> Tally:
    """How the procedure ends, against what everyone really did in the window."""
    count = Counter()
    for seed in range(first, first + RUNS):
        window = trial(random.Random(seed))
        verdict, _, players = method.judge(window.played, chosen, complete=complete)
        best, second = sorted(window.truth, reverse=True)[:2]
        tie, clear = best - second < 1e-9, best - second >= CLEAR
        count.update({verdict.outcome: 1, "clear": clear})
        if len(verdict.leaders) != 1:
            continue
        leader = number(verdict.leaders[0])
        right = not tie and window.truth[leader] == best
        count.update({"leads": leader == watched, "right": right, ("role", role_of(leader)): 1})
        count.update({"short": leader % 2, "guest": leader >= len(SQUAD)})
        safe = strength(verdict, players, chosen.margin)
        for margin in (STRICT, LOOSE):
            if safe > margin:
                count.update({("confirmed", margin): 1, ("wrong", margin): not right})
                count.update({("resolved", margin): clear and right})
                count.update({("watched", margin): leader == watched})
    return Tally(count, RUNS)


def role_of(player: int) -> str:
    return SQUAD[player] if player < len(SQUAD) else "guest"


def pct(share: float) -> str:
    return "none" if share != share else f"{100 * share:.1f}%"


def resolved(s: Tally, margin: float = STRICT) -> float:
    clear = s.count["clear"]
    return s.count["resolved", margin] / clear if clear else float("nan")


# Experiments. Each gives a title, columns and one function per row, so rows run in parallel.

Row = Callable[[], list[object]]
Experiment = tuple[str, list[str], list[Row]]

# How well the expectation of a role is known. The club's style moves what a role can produce by
# this much, and outsiders are seen at the rate in the archive, where keepers are almost absent.
STYLE = 0.3
SEEN = {"forward": 20, "midfielder": 22, "defender": 5, "goalkeeper": 1}  # Per ten matches.


def outside(matches: int) -> dict[str, float]:
    """Error of a reference made of outside players only, by role."""
    return {r: sqrt(STYLE**2 + (SPREAD**2 + 1) / (n * matches / 10)) for r, n in SEEN.items()}


def drawn(errors: dict[str, float]) -> Callable[[random.Random], dict[str, float]]:
    return lambda rng: {role: rng.gauss(0, e) for role, e in errors.items()}


def outcomes() -> Experiment:
    def row(name, trial, chosen):
        s = simulate(trial, chosen)
        cells = [s["provisional"], s["undetermined"]]
        for margin in (STRICT, LOOSE):
            cells += [s["confirmed", margin], s.wrong(margin), resolved(s, margin)]
        return [name, *cells]

    known, far = rules(), outside(100)
    cases = [(f"{n} matches each", varied(World(matches=n)), known) for n in (8, 12, 24, 60)]
    cases += [
        ("24, valued by unknown weights", varied(World(football=True, skills=profile)), known),
        (
            "24, role references from 100 outside matches",
            varied(World(off=drawn(far))),
            rules(roles=roles(error=far)),
        ),
    ]
    return (
        "outcomes · how windows end, and whether the confirmed person really had the best one",
        [
            "Ten players",
            "Provisional",
            "Undetermined",
            "Confirmed, 1.645",
            "Wrong",
            "Clear cases resolved",
            "Confirmed, 1.282",
            "Wrong",
            "Clear cases resolved",
        ],
        [partial(row, *case) for case in cases],
    )


def profile(rng: random.Random, i: int) -> dict[str, float]:
    """Everyone is better at some work than at other work, recorded or not."""
    return {name: rng.gauss(0, 0.3) for name in (*DOMAINS, "off_ball")}


def ties() -> Experiment:
    def row(name, ahead, swapped, noise):
        s = simulate(twins(ahead, World(swapped=swapped, noise=noise)), rules())
        cells = [name, {-0.8: "one's gain is the other's loss", 0.0: "unrelated"}[swapped]]
        cells.append("as declared" if noise == 1 else f"{noise:g} times the declared")
        return [
            *cells,
            *(s.wrong(m) if ahead else s["confirmed", m] for m in (STRICT, LOOSE)),
        ]

    cases = [("Exactly level", 0.0), ("0.1 apart", 0.1)]
    return (
        "ties · two who did the same, or almost, 24 matches each",
        ["Real difference", "Their errors", "Size of errors", "Separated or wrong, 1.645", "1.282"],
        [
            partial(row, name, ahead, swapped, noise)
            for name, ahead in cases
            for swapped, noise in ((0.0, 1), (-0.8, 1), (0.0, 2), (-0.8, 2))
        ],
    )


# Alternatives to the candidate's margin, for comparison only. All see the same merit, the same
# limits on evidence and no gaps. Each returns how firmly the leader is ahead, on its own scale.


def fixed_lead(own: dict[str, list[method._Result]], players) -> float:
    merits = sorted((a.merit for a in players.values()), reverse=True)
    return merits[0] - merits[1]


def by_error(own, players, errors: dict[str, float], together: Callable) -> float:
    leader = max(players, key=lambda p: players[p].merit)
    return min(
        (players[leader].merit - a.merit) / together(errors[leader], errors[p])
        for p, a in players.items()
        if p != leader
    )


def declared(own, players, together: Callable) -> float:
    return by_error(own, players, {p: a.error for p, a in players.items()}, together)


def sampling(own) -> dict[str, float]:
    """Error of an average as an estimate of ability: matches and sessions vary, pooled."""
    inside = between = scale = 0.0
    rows = groups = 0
    for results in own.values():
        sessions = defaultdict(list)
        for r in results:
            sessions[r.source.session].append(r.value)
        means = {s: fmean(v) for s, v in sessions.items()}
        centre = fmean(r.value for r in results)
        inside += fsum((x - means[s]) ** 2 for s, v in sessions.items() for x in v)
        between += fsum(len(v) * (means[s] - centre) ** 2 for s, v in sessions.items())
        scale += len(results) - fsum(len(v) ** 2 for v in sessions.values()) / len(results)
        rows, groups = rows + len(results), groups + len(sessions)
    match = inside / (rows - groups)
    session = max(0.0, (between - (groups - len(own)) * match) / scale)
    return {
        p: sqrt(
            match / len(results)
            + session
            * fsum(c * c for c in Counter(r.source.session for r in results).values())
            / len(results) ** 2
        )
        for p, results in own.items()
    }


def ability(own, players) -> float:
    return by_error(own, players, sampling(own), hypot)


def group_model(own, players) -> float:
    """Version 3: true levels scatter around the group, and thin records are drawn towards it."""
    errors = {p: e * e for p, e in sampling(own).items()}
    merits = {p: a.merit for p, a in players.items()}

    def fit(spread):
        weights = {p: 1 / (errors[p] + spread) for p in merits}
        centre = fsum(merits[p] * w for p, w in weights.items()) / fsum(weights.values())
        return centre, fsum(w * (merits[p] - centre) ** 2 for p, w in weights.items())

    low, high = 0.0, (max(merits.values()) - min(merits.values())) ** 2
    if fit(0.0)[1] <= len(merits) - 1:
        return -1.0
    for _ in range(40):
        middle = (low + high) / 2
        low, high = (middle, high) if fit(middle)[1] > len(merits) - 1 else (low, middle)
    centre = fit(high)[0]
    trust = {p: high / (high + errors[p]) for p in merits}
    level = {p: centre + trust[p] * (merits[p] - centre) for p in merits}
    leader = max(merits, key=merits.get)
    return -fsum(
        NormalDist(level[leader] - level[p], sqrt(high * (2 - trust[leader] - trust[p]))).cdf(0)
        for p in merits
        if p != leader
    )


RIVAL_METHODS = {
    "One fixed lead for everyone": fixed_lead,
    "Match-to-match variation as error": ability,
    "Version 3: model of the group": group_model,
    "Errors of the record, averaged out": partial(declared, together=hypot),
    "**Errors of the record, added**": partial(declared, together=lambda a, b: a + b),
}


def firmness(name: str, trial: Trial, seeds: Iterable[int], chosen: Rules):
    """For each window, how firmly the leader is ahead, whether rightly, and if it was clear."""
    for seed in seeds:
        window = trial(random.Random(seed))
        windows = defaultdict(list)
        for a in window.played:
            windows[a.player].append(a)
        players = method._assess(windows, chosen)
        leader = max(players, key=lambda p: players[p].merit)
        best, second = sorted(window.truth, reverse=True)[:2]
        right = best - second > 1e-9 and window.truth[number(leader)] == best
        firm = -inf
        if players[leader].standing == "qualified":
            own = {p: method._readable(w, chosen) for p, w in windows.items()}
            firm = RIVAL_METHODS[name](own, players)
        yield firm, right, best - second >= CLEAR


def uneven(i: int) -> int:
    return 12 if i % 2 else 48


def methods() -> Experiment:
    def row(name):
        chosen = rules()
        # The limit that separates twins in at most 10% of tuning windows, however they err.
        limit = -inf
        for swapped in (0.0, -0.8):
            found = sorted(
                f
                for f, *_ in firmness(
                    name, twins(0, World(swapped=swapped)), range(TUNING, TUNING + RUNS), chosen
                )
            )
            limit = max(limit, found[-RUNS // 10 - 1])
        cells = []
        for case, trial in (
            ("tie", twins(0, World(swapped=-0.8))),
            ("tie", twins(0, World(swapped=-0.8, matches=uneven_twins))),
            ("varied", varied()),
            ("varied", varied(World(matches=uneven))),
            ("varied", varied(World(football=True, skills=profile))),
        ):
            rows = list(firmness(name, trial, range(HELD_OUT, HELD_OUT + RUNS), chosen))
            passed = [r for r in rows if r[0] > limit]
            if case == "tie":
                cells.append(len(passed) / RUNS)
                continue
            wrong, clear = sum(not r[1] for r in passed), sum(r[2] for r in rows)
            cells += [interval(wrong, len(passed)), sum(r[1] and r[2] for r in passed) / clear]
        return [name, *cells]

    return (
        "methods · each limit set to separate twins in at most 10% of other windows",
        [
            "Rule",
            "Twins separated, 24 each",
            "Twins separated, the others with 12 or 48",
            "24 each: wrong",
            "Clear cases resolved",
            "12 or 48 each: wrong",
            "Resolved",
            "24 each, unknown weights: wrong",
            "Resolved",
        ],
        [partial(row, name) for name in RIVAL_METHODS],
    )


def uneven_twins(i: int) -> int:
    return 12 if i < 2 else uneven(i)


def visited(guests: int, matches: int, lost: bool = False) -> Trial:
    line_up = (*SQUAD, *["forward"] * guests)
    world = World(line_up=line_up, matches=lambda i: 24 if i < len(SQUAD) else matches)

    def trial(rng):
        window = varied(world)(rng)
        if lost:
            window.played = [
                a.model_copy(update=LOST) if number(a.player) >= len(SQUAD) else a
                for a in window.played
            ]
        return window

    return trial


def thin() -> Experiment:
    def row(name, trial):
        s, chosen, count = simulate(trial, rules()), rules(), Counter()
        for seed in range(HELD_OUT, HELD_OUT + RUNS):  # If only the qualified could object.
            window = trial(random.Random(seed))
            _, _, players = method.judge(window.played, chosen)
            enough = {p: a for p, a in players.items() if a.standing == "qualified"}
            verdict = method._verdict(enough, chosen, True)
            if verdict.outcome == "confirmed":
                count["all"] += 1
                leader = number(verdict.leaders[0])
                count["passed"] += window.truth[leader] < max(window.truth)
        return [
            name,
            s["guest"],
            s["provisional"],
            s["undetermined"],
            s["confirmed", STRICT],
            s.wrong(),
            count["all"] / RUNS,
            interval(count["passed"], count["all"]),
        ]

    return (
        "thin · ten regulars with 24 matches, and guests",
        [
            "Guests",
            "A guest leads",
            "Provisional",
            "Undetermined",
            "Confirmed",
            "Wrong",
            "Confirmed if guests could not object",
            "Then passing over someone better",
        ],
        [
            partial(row, "None", varied()),
            partial(row, "1 with 1 match", visited(1, 1)),
            partial(row, "3 with 1 match", visited(3, 1)),
            partial(row, "3 with 4 matches", visited(3, 4)),
            partial(row, "1 with 1 match, unreadable", visited(1, 1, lost=True)),
        ],
    )


def sufficiency() -> Experiment:
    def row(share):
        cells = []
        for per_session in (1, 2, 4, 8):
            n = 0
            while True:
                n += 1
                results = [
                    method._Result(appearance(0, i, "forward", share, per_session, {}), 0.0, share)
                    for i in range(n)
                ]
                if method._information(results, rules()) >= rules().least_information:
                    break
            cells.append(str(n))
        return [f"{share:g} of a match", *cells]

    return (
        "sufficiency · matches until the playing time is enough, by formula",
        ["Played", "1 match per session", "2 per session", "4 per session", "8 per session"],
        [partial(row, share) for share in (1.0, 0.5)],
    )


def stopper(levels: Sequence[float]) -> Trial:
    """One person looks at their results after 16 matches and stops if they are strong."""

    def trial(rng):
        window = fixed(levels, World(matches=40))(rng)
        chosen = rules()
        own = window.played[:16]
        if fmean(r.value for r in method._readable(own, chosen)) > 0.5:
            window.played = own + window.played[40:]
            window.truth[0] = fmean(window.real[0][:16])
        return window

    return trial


def opportunity() -> Experiment:
    def row(name, trial, who, fair):
        s = simulate(trial, rules())
        return [name, pct(fair), s[who], s["confirmed", STRICT], s.wrong()]

    long, two = World(matches=40), "Two level above the rest, one stops at 16 if strong"
    return (
        "opportunity · equally able people who play different amounts",
        ["Players", "Fair share", "They lead", "Anyone confirmed", "Wrong about the window"],
        [
            partial(
                row,
                "Half with 24 matches, half with 60",
                fixed(EQUAL, World(matches=lambda i: 24 if i % 2 else 60)),
                "short",
                0.5,
            ),
            partial(
                row,
                "One plays a quarter of each match",
                fixed(EQUAL, World(share=lambda i: 1.0 if i else 0.25)),
                "leads",
                0.1,
            ),
            partial(row, "All play 40", fixed(EQUAL, long), "leads", 0.1),
            partial(row, "One stops at 16 if strong", stopper(EQUAL), "leads", 0.1),
            partial(row, "Two level above the rest, 40 each", fixed(TOP_TWO, long), "leads", 0.5),
            partial(row, two, stopper(TOP_TWO), "leads", 0.5),
        ],
    )


def hide(window: Window, count: int, *, weakest: bool, trace: str, rng: random.Random):
    """One of two level leaders loses matches. Every match keeps its place for everyone."""
    own = [a for a in window.played if a.player == "synthetic-0"]
    chosen = rules()
    order = sorted(own, key=lambda a: method._readable([a], chosen)[0].value)
    gone = {a.order for a in (order if weakest else rng.sample(own, len(own)))[:count]}
    if trace == "none":
        return [a for a in window.played if a.order not in gone or a.player != "synthetic-0"]
    if trace == "fixture gone":
        return [a for a in window.played if a.order not in gone]
    return [
        a.model_copy(update=LOST)
        if a.order in gone and (trace == "fixture" or a.player == "synthetic-0")
        else a
        for a in window.played
    ]


def losses() -> Experiment:
    def row(name, count, weakest, trace, complete=True):
        found, chosen, trial = Counter(), rules(), fixed(TOP_TWO)
        for seed in range(HELD_OUT, HELD_OUT + RUNS):
            window = trial(random.Random(seed))
            before, _, full = method.judge(window.played, chosen)
            kept = hide(window, count, weakest=weakest, trace=trace, rng=random.Random(seed))
            after, _, players = method.judge(kept, chosen, complete=complete)
            theirs = [
                v.outcome == "confirmed" and v.leaders == ("synthetic-0",) for v in (before, after)
            ]
            own, was = players["synthetic-0"], full["synthetic-0"].merit
            found.update(
                {
                    "leads": after.leaders == ("synthetic-0",),
                    "undetermined": after.outcome == "undetermined",
                    "before": theirs[0],
                    "after": theirs[1],
                    "new": after.outcome == "confirmed"
                    and (before.outcome, before.leaders) != (after.outcome, after.leaders),
                    "outside": not own.low - 1e-9 <= was <= own.high + 1e-9,
                }
            )
        return [
            name,
            {
                "own": "theirs, known",
                "fixture": "everyone's, known",
                "none": "theirs, no trace",
                "fixture gone": "everyone's, no trace",
            }[trace]
            + ("" if complete else ", history not complete"),
            *(found[k] / RUNS for k in ("leads", "undetermined", "before", "after")),
            str(found["new"]),
            str(found["outside"]),
        ]

    return (
        "losses · one of two level leaders loses some of 24 matches",
        [
            "They lose",
            "Loss",
            "They lead",
            "Undetermined",
            "They were confirmed",
            "They are confirmed",
            "New confirmations",
            "Real average outside the range",
        ],
        [
            partial(row, "1 weakest", 1, True, "own"),
            partial(row, "3 at random", 3, False, "own"),
            partial(row, "3 weakest", 3, True, "own"),
            partial(row, "8 weakest", 8, True, "own"),
            partial(row, "8 weakest", 8, True, "fixture"),
            partial(row, "8 weakest", 8, True, "none"),
            partial(row, "8 weakest", 8, True, "fixture gone"),
            partial(row, "8 weakest", 8, True, "none", False),
        ],
    )


def references() -> Experiment:
    def row(name, kind, matches):
        far = {r: sqrt((SPREAD**2 + 1) / (n * matches / 10)) for r, n in SEEN.items()}
        near = sqrt(SPREAD**2 + 1.9 / 24)  # One club member's window as a guide to the role.

        def judged(star: str | None, seed: int):
            rng = random.Random(seed)
            levels = [0.0] * len(SQUAD)
            if star:
                levels[SQUAD.index(star)] = 1.0
            window = fixed(levels)(rng)
            players = {p: [a for a in window.played if number(a.player) == p] for p in range(10)}
            raw = {p: method._readable(w, rules()) for p, w in players.items()}
            shown = {p: fmean(r.value for r in rs) for p, rs in raw.items()}
            shift, error = {}, {}
            for role in ROLES:
                style, seen = rng.gauss(0, STYLE), rng.gauss(0, far[role])
                club = [(shown[p] + style, near) for p in range(10) if SQUAD[p] == role]
                sources = [(seen, hypot(STYLE, far[role]))]
                if kind == "included":
                    sources += club
                elif kind == "separate":  # Someone the club knows who is not being compared.
                    sources.append((style + rng.gauss(0, near), near))
                expected, error[role] = method.benchmark(sources)
                shift[role] = (style - expected, style)
                for p in range(10):
                    if SQUAD[p] == role and kind == "left out":
                        rest = [
                            (shown[q] + style, near)
                            for q in range(10)
                            if SQUAD[q] == role and q != p
                        ]
                        shift[p] = style - method.benchmark(sources + rest)[0]
            if kind == "known":
                shift, error = {r: (0.0, 0.0) for r in ROLES}, dict.fromkeys(ROLES, 0.0)
            if kind == "left out":  # One standard per person cannot be stated as one per role.
                merits = {p: shown[p] + shift[p] for p in range(10)}
                return max(merits, key=merits.get), window, "not built"
            moved = [
                a.model_copy(
                    update={
                        "readings": {
                            n: Reading.model_construct(
                                state="measured",
                                value=r.value
                                + BETWEEN * composite(WEIGHTS[a.role]) * shift[a.role][0],
                            )
                            for n, r in a.readings.items()
                        }
                    }
                )
                for a in window.played
            ]
            verdict, _, _ = method.judge(moved, rules(roles=roles(error=error)))
            leader = number(verdict.leaders[0]) if len(verdict.leaders) == 1 else None
            return leader, window, verdict.outcome

        def cell(player, found):
            """How often they lead and are confirmed, both by the method's own verdict."""
            leads = [outcome for leader, _, outcome in found if leader == player]
            if kind == "left out":
                return pct(len(leads) / len(found))
            return f"{pct(len(leads) / len(found))}, {pct(leads.count('confirmed') / len(found))}"

        stars, awards, seeds = [], [], range(HELD_OUT, HELD_OUT + RUNS // 2)
        for role in ROLES:
            found = [judged(role, seed) for seed in seeds]
            stars.append(cell(SQUAD.index(role), found))
            awards += [(p, w.truth) for p, w, outcome in found if outcome == "confirmed"]
        keeper = cell(9, [judged(None, seed) for seed in seeds])
        rest = ["not built"] * 2
        if kind != "left out":
            wrong = sum(truth[p] < max(truth) for p, truth in awards)
            rest = [len(awards) / (4 * len(seeds)), interval(wrong, len(awards))]
        return [name, str(matches) if kind != "known" else "", *stars, keeper, *rest]

    return (
        "references · one person is a full spread better than nine equals",
        [
            "Who sets the standard of a role",
            "Outside matches",
            *(f"{role.capitalize()} leads, confirmed" for role in ROLES),
            "Ten equals: the only keeper leads (fair 10%), confirmed",
            "Anyone confirmed beside a standout",
            "Wrong",
        ],
        [
            partial(row, "Known exactly", "known", 10),
            *(
                partial(row, name, kind, n)
                for n in (10, 100)
                for name, kind in (
                    ("Outsiders and everyone at the club (version 3)", "included"),
                    ("**Outsiders only**", "outside"),
                    ("**Outsiders and one club member not compared**", "separate"),
                    ("Outsiders and the club without the person", "left out"),
                )
            ),
        ],
    )


SCHEMES = {
    "Equal weights": {role: tuple(int(w > 0) for w in ws) for role, ws in WEIGHTS.items()},
    "Role's own work only": {
        role: tuple(w if w > 1 else 0 for w in ws) for role, ws in WEIGHTS.items()
    },
    "3 for each core domain": {role: tuple(min(w, 3) for w in ws) for role, ws in WEIGHTS.items()},
    "**6 for the core**": WEIGHTS,
}


def positions() -> Experiment:
    def row(name):
        """The best window by weights nobody knows, in each role, at the same real merit."""
        chosen, found = rules(roles=roles(SCHEMES[name])), []
        total = Counter()
        for role in ROLES:
            star = SQUAD.index(role)

            def trial(rng, star=star):
                levels = [rng.gauss(0, 0.25) for _ in SQUAD]
                levels[star] = 1.0
                return invent(rng, levels, World(football=True, skills=profile))

            s = simulate(trial, chosen, watched=star)
            found += [f"{pct(s['leads'])}, {pct(s['watched', STRICT])}"]
            total.update({k: s.count[k, STRICT] for k in ("confirmed", "wrong")})
        return [name, *found, interval(total["wrong"], total["confirmed"])]

    return (
        "positions · someone a full spread better, valued by weights the method does not know",
        ["Weights", *(f"{r.capitalize()} leads, confirmed" for r in ROLES), "Wrong, all roles"],
        [partial(row, name) for name in SCHEMES],
    )


def coverage() -> Experiment:
    def row(name, size, unread=()):
        chosen = rules(unmeasured={"off-ball work": size}, roles=roles(unread=unread))
        s = simulate(varied(World(matches=60, football=True, skills=profile)), chosen)
        return [
            name,
            f"±{size}",
            s["undetermined"],
            s["provisional"],
            s["confirmed", STRICT],
            s.wrong(),
            resolved(s),
        ]

    return (
        "coverage · work that nothing measures and work not validated, 60 matches each",
        [
            "Not validated",
            "Unmeasured work may move merit by",
            "Undetermined",
            "Provisional",
            "Confirmed",
            "Wrong",
            "Clear cases resolved",
        ],
        [
            *(partial(row, "Nothing", size) for size in (0.01, 0.05, 0.1, 0.2)),
            partial(row, "Possession", 0.05, ("possession",)),
            partial(row, "Defending", 0.05, ("defending",)),
            partial(row, "Goalkeeping", 0.05, ("goalkeeping",)),
        ],
    )


def controlling() -> Experiment:
    def row(away, known, least):
        def trial(rng):
            window = invent(rng, [1.0, *(rng.gauss(0, 0.25) for _ in SQUAD[1:])], World())
            window.played = [
                a
                if a.player != "synthetic-0"
                else a.model_copy(
                    update={
                        "controller": known,
                        "readings": {
                            n: Reading.model_construct(state="measured", value=r.value * (1 - away))
                            for n, r in a.readings.items()
                        },
                    }
                )
                for a in window.played
            ]
            return window

        s = simulate(trial, rules(own_pro_low=least))
        return [
            pct(away),
            "yes" if known == "any" else "no",
            pct(1 - least) if known == "any" else "",
            s["leads"],
            s["watched", STRICT],
            s["confirmed", STRICT] - s["watched", STRICT],
            s["undetermined"],
        ]

    return (
        "controlling · the best of ten players is on ANY and loses own-pro actions",
        [
            "Actions lost",
            "Recorded as on ANY",
            "Loss treated as plausible",
            "They lead",
            "They are confirmed",
            "Someone else is confirmed",
            "Undetermined",
        ],
        [
            partial(row, *case)
            for case in (
                (0.0, "own", 0.8),
                (0.1, "own", 0.8),
                (0.2, "own", 0.8),
                (0.0, "any", 0.9),
                (0.1, "any", 0.9),
                (0.0, "any", 0.8),
                (0.2, "any", 0.8),
            )
        ],
    )


def spell_deduction(results: Sequence[float], length: int = 8) -> float:
    """Version 3's extra cost: the average shortfall of every run of eight, overlaps included."""
    runs = [results[i : i + length] for i in range(len(results) - length + 1)]
    return fmean(min(0.0, fmean(run)) for run in runs) if runs else 0.0


def consistency() -> Experiment:
    def row(name, results):
        own = [
            method._Result(appearance(0, i, "forward", 1, 4, {}), x, 1)
            for i, x in enumerate(results)
        ]
        course = " / ".join(f"{x:+.2f}" for x in method._course(own))
        return [name, f"{fmean(results):+.2f}", course, f"{spell_deduction(results):+.2f}"]

    cases = {
        "Steady": [0.0] * 24,
        "Every other match poor": [-1.0, 1.0] * 12,
        "Poor first third": [-1.0] * 8 + [0.5] * 16,
        "Poor middle third": [0.5] * 8 + [-1.0] * 8 + [0.5] * 8,
        "Poor last third": [0.5] * 16 + [-1.0] * 8,
        "One bad match at the start of 16 good ones": [-2.0] + [0.1] * 15,
        "The same bad match in the middle": [0.1] * 7 + [-2.0] + [0.1] * 8,
    }
    return (
        "consistency · what the average, the course and version 3's deduction see",
        ["Results", "Average", "First, middle and last third", "Version 3 would also deduct"],
        [partial(row, *case) for case in cases.items()],
    )


def influence() -> Experiment:
    def row(context, extra, shared):
        chosen = rules(
            context_limit=context, cover_limit=extra, achievement_limit=extra, shared_limit=shared
        )

        def trial(rng, gap):
            """Everything favors player 0: strong decisive matches, cover and achievement."""
            world = World(
                matches=40,
                line_up=("midfielder", "midfielder"),
                form=lambda i, n: 0 if i else 1.4 if n % 8 == 0 else -0.2,
            )
            window = invent(rng, [0.0, gap], world)
            credit = tuple(
                Extra(kind=kind, event=e, counted_in=None, quality=1.0, doubt=0.0)
                for e, kind in enumerate(("cover", "achievement"))
            )
            window.played = [
                a.model_copy(
                    update={"importance": 1.0, "extras": () if number(a.player) else credit}
                )
                if a.order % 8 == 0
                else a
                for a in window.played
            ]
            return window

        found = [simulate(partial(trial, gap=g), chosen) for g in (0, 0.25, 0.5, 1)]
        cells = [f"{pct(s['leads'])}, {pct(s['watched', STRICT])}" for s in found]
        return [str(context), str(extra), str(shared), *cells]

    return (
        "influence · someone with every secondary credit leads one rival, and is confirmed",
        [
            "Context limit",
            "Cover and achievement, each",
            "All together",
            "Equal rival",
            "Rival better by 0.25",
            "By 0.5",
            "By 1.0",
        ],
        [
            partial(row, *case)
            for case in ((0, 0, 0), (0.1, 0.05, 0.15), (0.1, 0.1, 0.3), (0.3, 0.2, 0.7))
        ],
    )


def assumptions() -> Experiment:
    def heavy(rng: random.Random) -> float:
        return rng.gauss(0, 1) / sqrt(2 * rng.gammavariate(2, 0.5))  # Student t, 4 degrees.

    def rare(rng: random.Random) -> float:
        """A count that is usually 0, standardized: Poisson with an average of a half."""
        left, count = rng.random(), 0
        chance = exp(-0.5)
        while left > chance:
            left, count = left - chance, count + 1
            chance *= 0.5 / count
        return (count - 0.5) / sqrt(0.5)

    def row(name, world, spread=SPREAD, **changes):
        s = simulate(varied(world, spread), rules(**changes))
        level = simulate(twins(0, replace(world, swapped=-0.8)), rules(**changes))
        return [name, level["confirmed", STRICT], s["confirmed", STRICT], s.wrong(), resolved(s)]

    wide = roles()
    wide["forward"]["spread"] *= 0.8  # Forwards really vary by a quarter more than assumed.
    return (
        "assumptions · what if the invented windows are different, 24 matches each",
        ["Case", "Swapped twins separated", "Confirmed", "Wrong", "Clear cases resolved"],
        [
            partial(row, "As assumed", BASE),
            partial(row, "Extreme matches more common", World(draw=heavy)),
            partial(row, "One match per session", World(per_session=1)),
            partial(row, "Eight matches per session", World(per_session=8)),
            partial(row, "Players differ half as much", BASE, 0.25),
            partial(row, "Players differ twice as much", BASE, 1.0),
            partial(row, "Errors twice as large as declared", World(noise=2)),
            partial(row, "Same, and declared", World(noise=2), match_error=1.0, session_error=0.5),
            partial(row, "Forwards' spread set 20% too low", BASE, roles=wide),
            partial(row, "Statistics rise and fall together", World(overlap=0.4)),
            partial(row, "Rare actions, at most one or two a match", World(draw=rare)),
            partial(row, "Roles change every other session", World(switching=True)),
            partial(row, "One pads safe passes by half a spread", World(padding=0.5)),
            partial(row, "By a full spread", World(padding=1.0)),
        ],
    )


EXPERIMENTS: dict[str, Callable[[], Experiment]] = {
    f.__name__: f
    for f in (
        *(outcomes, ties, methods, thin, sufficiency, opportunity, losses, references),
        *(positions, coverage, controlling, consistency, influence, assumptions),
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
    print(f"{RUNS} windows per scenario. Python {sys.version.split()[0]}.", flush=True)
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
