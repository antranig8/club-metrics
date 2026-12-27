"""Synthetic scenarios behind docs/phase-3a.md. Uses no player data and scores nobody.

Every number here is a scenario input, never a proposed weight, threshold or cap. Merit is
measured in units of one appearance's noise: candidates differ by TAU, appearances by SIGMA.
Rules are given the true TAU and SIGMA, so real performance would be somewhat worse.

    uv run --frozen python scripts/methodology_scenarios.py [scenario ...]
"""

import random
import sys
from collections.abc import Callable
from concurrent.futures import ProcessPoolExecutor
from math import erf, sqrt
from statistics import fmean, median, pstdev

RUNS = 20_000
TAU, SIGMA = 0.5, 1.0  # Reliability of one appearance = 0.2, as for EA's rating so far.
CANDIDATES = 10
COMPARABLE = 0.10  # Illustrative. A rival is comparable if this likely to be truly better.


def table(title: str, columns: list[str], rows: list[list[object]]) -> str:
    lines = [f"\n## {title}\n", "| " + " | ".join(columns) + " |", "|" + "---|" * len(columns)]
    for row in rows:
        cells = (f"{v:.2f}" if isinstance(v, float) else str(v) for v in row)
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def pct(count: float, total: float) -> str:
    return f"{100 * count / total:.0f}%" if total else "none"


def best(values: list[float]) -> int:
    return max(range(len(values)), key=values.__getitem__)


def observe(rng: random.Random, merit: list[float], games: list[int], noise=SIGMA) -> list[float]:
    """Each candidate's average over their own appearances."""
    return [rng.gauss(m, noise / sqrt(n)) for m, n in zip(merit, games, strict=True)]


def pull(n: int, noise: float = SIGMA) -> float:
    """Share of an average that partial pooling keeps. The rest moves to the common mean."""
    return TAU**2 / (TAU**2 + noise**2 / n)


def shrink(averages: list[float], games: list[int], noise: float = SIGMA) -> list[float]:
    return [x * pull(n, noise) for x, n in zip(averages, games, strict=True)]


def comparable(averages: list[float], games: list[int], noise: float = SIGMA) -> list[int]:
    """The leader and everyone with a fair chance of being truly better than the leader."""
    middle = shrink(averages, games, noise)
    spread = [pull(n, noise) * noise**2 / n for n in games]
    lead = best(middle)

    def chance(i: int) -> float:
        gap = (middle[i] - middle[lead]) / sqrt(spread[i] + spread[lead])
        return (1 + erf(gap / sqrt(2))) / 2

    return [i for i in range(len(games)) if i == lead or chance(i) >= COMPARABLE]


def attendance() -> str:
    """Half the candidates play 10 matches and half play 40. Merit ignores attendance."""
    rng = random.Random(1)
    games = [10] * 5 + [40] * 5
    rules: dict[str, Callable[[list[float]], int | None]] = {
        "Total of all appearances": lambda x: best(
            [(a + 1) * n for a, n in zip(x, games, strict=True)]
        ),
        "Plain average": best,
        "Pooled average": lambda x: best(shrink(x, games)),
        "Lower bound (pooled - 1 SE)": lambda x: best(
            [s - sqrt(pull(n) * SIGMA**2 / n) for s, n in zip(shrink(x, games), games, strict=True)]
        ),
        "Spread-matched average": lambda x: best(
            [a * sqrt(pull(n)) for a, n in zip(x, games, strict=True)]
        ),
        "Plain and pooled agree": lambda x: (
            lead if (lead := best(x)) == best(shrink(x, games)) else None
        ),
    }
    result = {name: [0, 0, 0, 0.0] for name in rules}
    twins = {name: [0, 0] for name in rules}
    for _ in range(RUNS):
        merit = [rng.gauss(0, TAU) for _ in games]
        averages = observe(rng, merit, games)
        # The same draw again, but the first and last candidates are equally outstanding.
        equal = [1.5 * TAU, *merit[1:-1], 1.5 * TAU]
        equal_averages = observe(rng, equal, games)
        for name, rule in rules.items():
            if (winner := rule(averages)) is not None:
                tally = result[name]
                tally[0] += 1
                tally[1] += winner < 5
                tally[2] += winner == best(merit)
                tally[3] += (max(merit) - merit[winner]) / TAU
            if (winner := rule(equal_averages)) in (0, 9):
                twins[name][winner == 9] += 1
    return table(
        "attendance · 10 against 40 appearances, merit unrelated to attendance",
        [
            "Rule",
            "Decides",
            "Won by a 10-match player (fair 50%)",
            "Equally outstanding pair, 10-match player wins (fair 50%)",
            "Truly best wins",
            "Merit lost (SD)",
        ],
        [
            [
                name,
                pct(decided, RUNS),
                pct(low, decided),
                pct(twins[name][0], sum(twins[name])),
                pct(right, decided),
                lost / decided,
            ]
            for name, (decided, low, right, lost) in result.items()
        ],
    )


def evidence_floor() -> str:
    """How a minimum changes the advantage of small samples. The rest play 40 matches."""
    rng = random.Random(2)
    rows = []
    for low in (3, 5, 10, 15, 20, 30):
        games = [low] * 5 + [40] * 5
        plain = pooled = agree = 0
        for _ in range(RUNS):
            averages = observe(rng, [rng.gauss(0, TAU) for _ in games], games)
            a, b = best(averages), best(shrink(averages, games))
            plain, pooled, agree = plain + (a < 5), pooled + (b < 5), agree + (a == b)
        rows.append([low, pct(plain, RUNS), pct(pooled, RUNS), pct(agree, RUNS)])
    return table(
        "evidence_floor · share won by the low-attendance half (fair 50%)",
        ["Their appearances", "Plain average", "Pooled average", "Both name one winner"],
        rows,
    )


def window() -> str:
    """What one month or one season can separate when everybody plays equally often."""
    rng = random.Random(3)
    rows = []
    for noise in (1.5, SIGMA, 0.7):
        for n in (4, 8, 15, 30, 60):
            games = [n] * CANDIDATES
            right = clear = clear_right = size = kept = 0
            for _ in range(RUNS):
                merit = [rng.gauss(0, TAU) for _ in games]
                averages = observe(rng, merit, games, noise)
                group = comparable(averages, games, noise)
                hit = best(averages) == best(merit)
                right += hit
                clear += len(group) == 1
                clear_right += hit and len(group) == 1
                size += len(group)
                kept += best(merit) in group
            rows.append(
                [
                    f"{TAU**2 / (TAU**2 + noise**2):.2f}",
                    n,
                    pct(right, RUNS),
                    size / RUNS,
                    pct(kept, RUNS),
                    pct(clear, RUNS),
                    pct(clear_right, clear),
                ]
            )
    return table(
        "window · ten candidates, equal attendance",
        [
            "Reliability of one appearance",
            "Appearances each",
            "Truly best leads",
            "Comparable group size",
            "Group contains the truly best",
            "Clear leader",
            "Clear leader is truly best",
        ],
        rows,
    )


# Attack, use of the ball, defending, saves. What each role's merit shows up in, and the output
# and spread of an ordinary player there, in arbitrary raw units.
ROLES = {
    "forward": ((0.6, 0.25, 0.15, 0), (3.0, 1.0, 0.5, 0), (1.5, 0.6, 0.5, 0)),
    "midfielder": ((1 / 3, 1 / 3, 1 / 3, 0), (1.5, 2.0, 1.5, 0), (1.2, 1.0, 1.0, 0)),
    "defender": ((0.15, 0.25, 0.6, 0), (0.3, 1.2, 2.5, 0), (0.4, 0.6, 1.2, 0)),
    "goalkeeper": ((0, 0.2, 0, 0.8), (0, 0.6, 0, 3.0), (0, 0.4, 0, 1.5)),
}
SQUAD = ["forward"] * 3 + ["midfielder"] * 4 + ["defender"] * 2 + ["goalkeeper"]


def positions() -> str:
    """Whether the truly best player can win from each role. 30 appearances each."""
    rng = random.Random(4)
    n = 30

    def raw(role: str, skill: list[float]) -> list[float]:
        _, mean, spread = ROLES[role]
        return [m + s * k for m, s, k in zip(mean, spread, skill, strict=True)]

    def deviations(role: str, output: list[float], norm=None) -> list[float]:
        _, mean, spread = ROLES[role]
        return [
            (o - m) / s if s else 0.0 for o, m, s in zip(output, norm or mean, spread, strict=True)
        ]

    def mix(weights, values) -> float:
        # Constant length, so that no role is louder only because its merit is concentrated.
        size = sqrt(sum(w * w for w in weights))
        return sum(w * v for w, v in zip(weights, values, strict=True)) / size if size else 0.0

    today = (1, 1, 0, 0)  # Only attack and passing have cross-checked statistics.

    def scores(outputs, club):
        yield "Raw totals, one weighting", [sum(o) for o in outputs]
        yield (
            "Role-referenced, today's cross-checked fields",
            [
                mix([w * t for w, t in zip(ROLES[r][0], today, strict=True)], deviations(r, o))
                for r, o in zip(SQUAD, outputs, strict=True)
            ],
        )
        yield (
            "Role-referenced, all dimensions, norms from own club",
            [
                mix(ROLES[r][0], deviations(r, o, club[r]))
                for r, o in zip(SQUAD, outputs, strict=True)
            ],
        )
        yield (
            "Role-referenced, all dimensions, known norms",
            [mix(ROLES[r][0], deviations(r, o)) for r, o in zip(SQUAD, outputs, strict=True)],
        )

    won: dict[str, dict[str, int]] = {}
    top: dict[str, dict[str, int]] = {}
    was_best = dict.fromkeys(ROLES, 0)
    for _ in range(RUNS):
        skills = [[rng.gauss(0, TAU) for _ in range(4)] for _ in SQUAD]
        merit = [mix(ROLES[r][0], s) for r, s in zip(SQUAD, skills, strict=True)]
        seen = [[rng.gauss(k, SIGMA / sqrt(n)) for k in s] for s in skills]
        outputs = [raw(r, s) for r, s in zip(SQUAD, seen, strict=True)]
        club = {
            role: [
                fmean(o[d] for r, o in zip(SQUAD, outputs, strict=True) if r == role)
                for d in range(4)
            ]
            for role in ROLES
        }
        leader = best(merit)
        was_best[SQUAD[leader]] += 1
        for name, values in scores(outputs, club):
            winner = best(values)
            won.setdefault(name, dict.fromkeys(ROLES, 0))[SQUAD[winner]] += 1
            top.setdefault(name, dict.fromkeys(ROLES, 0))[SQUAD[leader]] += winner == leader
    return table(
        "positions · how often the truly best player wins, by that player's role",
        ["Method", *ROLES, "Awards won F/M/D/K (fair 30/40/20/10)"],
        [
            [
                name,
                *(pct(top[name][r], was_best[r]) for r in ROLES),
                "/".join(pct(won[name][r], RUNS)[:-1] for r in ROLES),
            ]
            for name in won
        ],
    )


def role_norms() -> str:
    """Norms estimated from few people carry those people's quality into every comparison."""
    rng = random.Random(5)
    norms, awards = 400, 100
    rows = []
    for people in (2, 5, 10, 30, None):
        right = 0
        shares = []
        for _ in range(norms):
            error = {
                r: rng.gauss(0, sqrt((TAU**2 + SIGMA**2 / 10) / people)) if people else 0.0
                for r in ROLES
            }
            share = 0
            for _ in range(awards):
                merit = [rng.gauss(0, TAU) for _ in SQUAD]
                averages = observe(rng, merit, [30] * CANDIDATES)
                winner = best([a - error[r] for a, r in zip(averages, SQUAD, strict=True)])
                right += winner == best(merit)
                share += SQUAD[winner] == "forward"
            shares.append(share / awards)
        # Remove the part that comes from simulating a limited number of awards.
        p = fmean(shares)
        swing = sqrt(max(0.0, pstdev(shares) ** 2 - p * (1 - p) / awards))
        rows.append([people or "known", pct(right, norms * awards), f"±{100 * swing:.0f} points"])
    return table(
        "role_norms · 10 appearances per reference person",
        ["Reference people per role", "Truly best wins", "Forwards' share of awards (fair 30%)"],
        rows,
    )


def mislabelled() -> str:
    """An average forward is listed as a defender. Everyone plays 30 matches."""
    rng = random.Random(14)
    n = 30
    loads, mean, spread = ROLES["defender"]
    _, forward_mean, forward_spread = ROLES["forward"]
    rows = []
    for name, used in (("Cross-checked fields only", (1, 1, 0)), ("All dimensions", (1, 1, 1))):
        w = [a * b for a, b in zip(loads, used, strict=False)]
        size = sqrt(sum(x * x for x in w))
        won = [0, 0]
        for _ in range(RUNS):
            rivals = max(rng.gauss(0, sqrt(TAU**2 + SIGMA**2 / n)) for _ in range(9))
            output = [
                m + s * rng.gauss(0, SIGMA / sqrt(n))
                for m, s in zip(forward_mean[:3], forward_spread[:3], strict=True)
            ]
            z = [(o - m) / s for o, m, s in zip(output, mean, spread, strict=False)]
            capped = [max(-2.0, min(2.0, x)) for x in z]
            for i, values in enumerate((z, capped)):
                won[i] += sum(a * b for a, b in zip(w, values, strict=True)) / size > rivals
        rows.append([name, *(pct(x, RUNS) for x in won)])
    return table(
        "mislabelled · an average forward listed as a defender wins (fair 10%)",
        ["Evidence", "Unlimited deviations", "Each deviation capped at 2"],
        rows,
    )


def consistency() -> str:
    """Which summary respects sustained quality without punishing variance itself?"""
    rng = random.Random(6)
    n = 30

    def one_off(r: random.Random) -> float:
        return 5.0 if r.random() < 0.1 else r.gauss(-0.3, 0.6)

    profiles = {
        "steady good": lambda r: r.gauss(0.5, 0.6),
        "streaky good": lambda r: r.gauss(0.5, 1.5),
        "steady average": lambda r: r.gauss(0.0, 0.3),
        "poor with rare peaks": one_off,
    }
    rules = {
        "Average": fmean,
        "Average, each match capped at 2": lambda v: fmean(max(-2.0, min(2.0, x)) for x in v),
        "Median": median,
        "Average - 0.5 SD": lambda v: fmean(v) - 0.5 * pstdev(v),
        "Average of best five": lambda v: fmean(sorted(v)[-5:]),
        "Share of matches above role norm": lambda v: fmean(x > 0 for x in v),
    }
    pairs = [
        ("steady good", "poor with rare peaks"),
        ("steady good", "streaky good"),
        ("streaky good", "steady average"),
    ]
    beats = {name: [0.0] * len(pairs) for name in rules}
    for _ in range(RUNS // 4):
        drawn = {name: [draw(rng) for _ in range(n)] for name, draw in profiles.items()}
        for name, rule in rules.items():
            value = {profile: rule(v) for profile, v in drawn.items()}
            for i, (a, b) in enumerate(pairs):
                beats[name][i] += (value[a] > value[b]) + 0.5 * (value[a] == value[b])
    return table(
        "consistency · how often the first profile ranks above the second, 30 appearances",
        ["Summary", *(f"{a} over {b}" for a, b in pairs)],
        [[name, *(pct(c, RUNS // 4) for c in counts)] for name, counts in beats.items()],
    )


def decisive() -> str:
    """Equal players, one of whom happened to play 6 decisive matches of 30."""
    rng = random.Random(7)

    def average(values: list[float], decisive: int, weight: float) -> float:
        heavy, rest = values[:decisive], values[decisive:]
        return (weight * sum(heavy) + sum(rest)) / (weight * decisive + len(rest))

    def label_wins(values: list[float]) -> float:
        # A match called decisive only because it went well.
        weights = [3.0 if i < 6 and v > 0 else 1.0 for i, v in enumerate(values)]
        return sum(w * v for w, v in zip(weights, values, strict=True)) / sum(weights)

    rules = {
        "Weighted average, weight 3": lambda v: average(v, 6, 3),
        "Bonus per good decisive match": lambda v: fmean(v) + 0.1 * sum(x > 0.5 for x in v[:6]),
        "Weight 3 only if the match was won": label_wins,
    }
    count = dict.fromkeys(rules, 0)
    for _ in range(RUNS):
        a = [rng.gauss(0, SIGMA) for _ in range(30)]
        b = fmean(rng.gauss(0, SIGMA) for _ in range(30))
        for name, rule in rules.items():
            count[name] += rule(a) > b
    first = table(
        "decisive · equal merit, one candidate played 6 decisive matches",
        ["Treatment", "That candidate finishes ahead (fair 50%)"],
        [[name, pct(c, RUNS)] for name, c in count.items()],
    )
    rows = []
    for weight in (1, 2, 3, 5, 10):
        upset = 0
        for _ in range(RUNS):
            hero = [rng.gauss(3, SIGMA) for _ in range(3)]
            hero += [rng.gauss(-0.3, SIGMA) for _ in range(27)]
            solid = [rng.gauss(0.5, SIGMA) for _ in range(30)]
            upset += average(hero, 3, weight) > average(solid, 3, weight)
        rows.append([weight, pct(upset, RUNS)])
    return (
        first
        + "\n"
        + table(
            "decisive_cap · three heroic decisive matches, otherwise below par",
            ["Weight of a decisive match", "Overtakes a sustained good performer"],
            rows,
        )
    )


def disputed() -> str:
    """One candidate has passing disputed in 12 of 20 matches. Three equal skills are scored."""
    rng = random.Random(8)
    n, bad, gap, floor = 20, 12, 1.4, 10
    names = (
        "Drop disputed matches",
        "Count disputed passing as zero",
        "Always use the higher source",
        "Always use the lower source",
        "Leave only disputed passing unknown",
        "Same, and both sources must name that winner",
    )
    rows = [[name] for name in names]
    for own in (1, 0):  # Whether the surplus really is the candidate's.
        tally = {name: [0, 0, 0] for name in names}
        for _ in range(RUNS):
            skills = [[rng.gauss(0, TAU) for _ in range(3)] for _ in range(CANDIDATES)]
            merit = [sum(k) / sqrt(3) for k in skills]
            others = observe(rng, merit[1:], [n] * 9)
            passing, *rest = skills[0]
            # Averages over the 8 clean matches and the 12 disputed ones.
            clean = [rng.gauss(k, SIGMA / sqrt(n - bad)) for k in (passing, *rest)]
            dirty = [rng.gauss(k, SIGMA / sqrt(bad)) for k in (passing, *rest)]
            part = bad / n
            whole = sum(
                (1 - part) * c + part * d for c, d in zip(clean[1:], dirty[1:], strict=True)
            )

            def score(value: float, clean=clean, whole=whole, part=part) -> float:
                return (whole + (1 - part) * clean[0] + part * value) / sqrt(3)

            low = score(dirty[0] - gap * own)
            high = score(dirty[0] + gap * (1 - own))
            dropped = sum(clean) / sqrt(3) if n - bad >= floor else float("-inf")
            zero = score(-1.5)  # No passes at all is far below any role's norm.
            field = (whole + clean[0]) / sqrt(3)
            found = [best([x, *others]) for x in (dropped, zero, high, low, field)]
            found.append(found[4] if found[2] == found[3] == found[4] else None)
            for name, winner in zip(names, found, strict=True):
                if winner is not None:
                    tally[name][0] += 1
                    tally[name][1] += winner == 0
                    tally[name][2] += winner == best(merit)
        for row, (decided, affected, right) in zip(rows, tally.values(), strict=True):
            row += [pct(affected, RUNS), pct(right, decided), pct(RUNS - decided, RUNS)]
    return table(
        "disputed · one of ten candidates, minimum of 10 usable matches",
        [
            "Treatment",
            "Affected candidate wins if the surplus is theirs (fair 10%)",
            "Best wins",
            "Undecided",
            "Affected candidate wins if it is not (fair 10%)",
            "Best wins",
            "Undecided",
        ],
        rows,
    )


def double_counting() -> str:
    """Three equal skills. Shooting enters once, or as goals, shots and shots on target."""
    rng = random.Random(9)
    n = 30
    tally = {"One credit per family": [0, 0], "Three overlapping shooting counts": [0, 0]}
    for _ in range(RUNS):
        skills = [[rng.gauss(0, TAU) for _ in range(3)] for _ in range(CANDIDATES)]
        merit = [fmean(s) for s in skills]
        seen = [[rng.gauss(k, SIGMA / sqrt(n)) for k in s] for s in skills]
        once = [fmean(s) for s in seen]
        thrice = [(3 * s[0] + s[1] + s[2]) / 5 for s in seen]
        shooter = best([s[0] for s in skills])
        for name, values in zip(tally, (once, thrice), strict=True):
            winner = best(values)
            tally[name][0] += winner == best(merit)
            tally[name][1] += winner == shooter
    return table(
        "double_counting · ten candidates, three equally important skills",
        ["Method", "Truly best wins", "Best shooter wins"],
        [[name, pct(a, RUNS), pct(b, RUNS)] for name, (a, b) in tally.items()],
    )


def adaptability() -> str:
    """Two equal players. One covers another role in 10 of 30 matches, at a cost of 0.3."""
    rng = random.Random(10)
    cost, gap = 0.3, 1.0  # The other role's ordinary output is 1.0 lower on these statistics.
    count = {
        "Judged against their usual role": 0,
        "Judged against the role played": 0,
        "Role played, unfamiliarity cost known": 0,
        "Role played, plus 0.1 per role covered": 0,
    }
    for _ in range(RUNS):
        home = sum(rng.gauss(0, SIGMA) for _ in range(20))
        away = sum(rng.gauss(-cost, SIGMA) for _ in range(10))
        rival = rng.gauss(0, SIGMA / sqrt(30))
        played = (home + away) / 30
        values = (played - gap / 3, played, played + cost / 3, played + 0.2)
        for name, value in zip(count, values, strict=True):
            count[name] += value > rival
    return table(
        "adaptability · equal merit, one candidate covers a second role",
        ["Treatment", "Versatile candidate finishes ahead (fair 50%)"],
        [[name, pct(c, RUNS)] for name, c in count.items()],
    )


def schedule() -> str:
    """Seven equal regulars. The first plays only 20 of 40 matches: the easier ones, or any."""
    rng = random.Random(11)
    runs = RUNS // 4
    rows = []
    for label, picks, spread in (
        ("Picks the easier half, difficulty varies by 0.5", True, 0.5),
        ("Picks the easier half, difficulty varies by 0.2", True, 0.2),
        ("Misses half at random, difficulty varies by 0.5", False, 0.5),
    ):
        prior = (SIGMA / spread) ** 2
        won = [0, 0, 0]
        for _ in range(runs):
            ease = [rng.gauss(0, spread) for _ in range(40)]
            if picks:
                ease.sort(reverse=True)
            others = [[rng.gauss(e, SIGMA) for e in ease] for _ in range(6)]
            own = fmean(rng.gauss(e, SIGMA) for e in ease[:20])
            averages = [fmean(o) for o in others]
            level = fmean(averages)
            attended = fmean(fmean(o[:20]) for o in others)
            missed = 2 * level - attended
            # Exact two-way fit. Only the first player's schedule differs, so averages suffice.
            # Random match effects pull each match towards the usual level and keep some bias.
            mine, base = own, level
            for _ in range(100):
                together = ((own - mine) + 6 * (attended - base)) / (7 + prior)
                without = 6 * (missed - base) / (6 + prior)
                mine, base = own - together, level - (together + without) / 2
            rest = max(averages)
            won[0] += own > rest
            won[1] += mine > base + rest - level
            won[2] += own - attended > rest - level
        rows.append([label, *(pct(w, runs) for w in won)])
    return table(
        "schedule · how often the 20-match player leads seven equals (14% if nothing mattered)",
        ["That player", "Plain average", "Random match effects", "Fixed match effects"],
        rows,
    )


def secondary() -> str:
    """Secondary evidence unrelated to merit. How much merit does each way of using it cost?"""
    rng = random.Random(12)
    caps = (0.25, 0.5, 1.0, 2.0)
    names = [
        "Merit only",
        *(f"Up to {c} SD, everyone" for c in caps),
        *(f"Up to {c} SD, comparable group only" for c in caps),
        "Picks freely within the comparable group",
    ]
    rows = [[name] for name in names]
    for n in (8, 40):
        games = [n] * CANDIDATES
        tally = [[0, 0.0] for _ in names]
        for _ in range(RUNS):
            merit = [rng.gauss(0, TAU) for _ in games]
            averages = observe(rng, merit, games)
            score = shrink(averages, games)
            extra = [rng.random() for _ in games]
            group = comparable(averages, games)

            def pick(cap: float, among, score=score, extra=extra) -> int:
                return max(among, key=lambda i: score[i] + cap * TAU * extra[i])

            winners = [best(score)]
            winners += [pick(c, range(CANDIDATES)) for c in caps]
            winners += [pick(c, group) for c in caps]
            winners.append(max(group, key=extra.__getitem__))
            for entry, winner in zip(tally, winners, strict=True):
                entry[0] += winner != winners[0]
                entry[1] += (max(merit) - merit[winner]) / TAU
        for row, (changed, lost) in zip(rows, tally, strict=True):
            row += [pct(changed, RUNS), lost / RUNS]
    return table(
        "secondary · evidence such as trophies, here unrelated to merit",
        [
            "Use of secondary evidence",
            "Changes the winner, 8 matches",
            "Merit lost (SD)",
            "Changes the winner, 40 matches",
            "Merit lost (SD)",
        ],
        rows,
    )


def weights() -> str:
    """Does the choice of weights matter more than which matches happened to be played?"""
    rng = random.Random(13)
    rows = []
    for n in (8, 40):
        same_weights = same_matches = 0
        for _ in range(RUNS):
            skills = [[rng.gauss(0, TAU) for _ in range(3)] for _ in range(CANDIDATES)]
            season = [[rng.gauss(k, SIGMA / sqrt(n)) for k in s] for s in skills]
            replay = [[rng.gauss(k, SIGMA / sqrt(n)) for k in s] for s in skills]
            first, second = ([rng.uniform(0.2, 0.5) for _ in range(3)] for _ in range(2))

            def lead(seen: list[list[float]], w: list[float]) -> int:
                return best([sum(a * b for a, b in zip(w, s, strict=True)) / sum(w) for s in seen])

            same_weights += lead(season, first) == lead(season, second)
            same_matches += lead(season, first) == lead(replay, first)
        rows.append([n, pct(same_weights, RUNS), pct(same_matches, RUNS)])
    return table(
        "weights · how often the winner stays the same",
        [
            "Appearances each",
            "Same matches, other weights (each 0.2 to 0.5)",
            "Same weights, matches replayed",
        ],
        rows,
    )


SCENARIOS = {
    f.__name__: f
    for f in (
        attendance,
        evidence_floor,
        window,
        positions,
        role_norms,
        mislabelled,
        consistency,
        decisive,
        disputed,
        double_counting,
        adaptability,
        schedule,
        secondary,
        weights,
    )
}


def run(name: str) -> str:
    return SCENARIOS[name]()


if __name__ == "__main__":
    chosen = sys.argv[1:] or list(SCENARIOS)
    if unknown := set(chosen) - SCENARIOS.keys():
        sys.exit(f"unknown scenario: {', '.join(sorted(unknown))}")
    sys.stdout.reconfigure(encoding="utf-8")
    with ProcessPoolExecutor() as pool:
        for text in pool.map(run, chosen):
            print(text)
