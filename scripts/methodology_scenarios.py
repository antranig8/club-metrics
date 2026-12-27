"""Synthetic scenarios behind docs/phase-3a.md. Uses no player data and scores nobody.

Every number here is a scenario input, never a proposed weight, threshold or cap. One
appearance has noise 1. Players' underlying levels differ by an unknown spread, so rules are
tested where players truly differ (0.5, a reliability of 0.2 per appearance), differ little
(0.25) and do not differ at all (0). Several cases reproduce the independent reviews of 3b421ec
and d3431de. Unless a case says otherwise, noise is normal, independent and known.

    uv run --frozen python scripts/methodology_scenarios.py [scenario ...]
"""

import random
import sys
from collections.abc import Callable, Sequence
from concurrent.futures import ProcessPoolExecutor
from itertools import product
from math import erfc, exp, fsum, pi, sqrt
from statistics import NormalDist, fmean, median, pstdev

RUNS = 10_000  # Standard error of a percentage: at most half a point.
SPREAD = 0.5
CANDIDATES = 10
CONFIDENCE = 0.90  # Illustrative joint probability for calling a leader separated.
NORMAL = NormalDist()
ROOT_2, ROOT_2PI = sqrt(2), sqrt(2 * pi)


def table(title: str, columns: list[str], rows: list[list[object]]) -> str:
    lines = [f"\n## {title}\n", "| " + " | ".join(columns) + " |", "|" + "---|" * len(columns)]
    for row in rows:
        cells = (f"{v:.2f}" if isinstance(v, float) else str(v) for v in row)
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def pct(count: float, total: float) -> str:
    return f"{100 * count / total:.0f}%" if total else "none"


def leaders(values: Sequence[float]) -> list[int]:
    top = max(values)
    return [i for i, value in enumerate(values) if value == top]


def best(values: Sequence[float]) -> int:
    """The single leader. Refuses a tie, which must never be settled by order."""
    leader, *tied = leaders(values)
    if tied:
        raise ValueError("exact tie")
    return leader


def observe(rng: random.Random, levels: list[float], info: list[float]) -> list[float]:
    """Averages over `info` independent appearances each."""
    return [rng.gauss(m, 1 / sqrt(k)) for m, k in zip(levels, info, strict=True)]


# The revised method.


def group(averages: list[float], info: list[float]) -> tuple[float, float]:
    """Centre of the candidates, and how much they differ beyond chance (DerSimonian-Laird)."""
    total = fsum(info)
    centre = fsum(k * x for k, x in zip(info, averages, strict=True)) / total
    excess = fsum(k * (x - centre) ** 2 for k, x in zip(info, averages, strict=True))
    excess -= len(info) - 1
    return centre, max(0.0, excess / (total - fsum(k * k for k in info) / total))


def balanced(averages: list[float], info: list[float]) -> list[float]:
    """Each average in units of how much averages over that much evidence vary in this group."""
    centre, variance = group(averages, info)
    return [(x - centre) / sqrt(variance + 1 / k) for x, k in zip(averages, info, strict=True)]


def joint_best(middle: list[float], variance: list[float], steps: int = 60) -> list[float]:
    """Probability that each candidate has the highest level, against all others at once."""
    if max(variance) <= 0:
        top = max(middle)
        winners = [m == top for m in middle]
        return [w / sum(winners) for w in winners]
    spread = [sqrt(max(v, 1e-9)) for v in variance]
    low = min(m - 5 * s for m, s in zip(middle, spread, strict=True))
    high = max(m + 5 * s for m, s in zip(middle, spread, strict=True))
    width = (high - low) / steps
    chance = [0.0] * len(middle)
    for step in range(steps):
        at = low + width * (step + 0.5)
        z = [(at - m) / s for m, s in zip(middle, spread, strict=True)]
        below = [max(0.5 * erfc(-v / ROOT_2), 1e-300) for v in z]
        every = 1.0
        for b in below:
            every *= b
        for i, (v, b, s) in enumerate(zip(z, below, spread, strict=True)):
            chance[i] += every / b * exp(-v * v / 2) / (ROOT_2PI * s) * width
    return chance


def chances(averages: list[float], info: list[float]) -> list[float]:
    centre, variance = group(averages, info)
    keep = [variance / (variance + 1 / k) for k in info]
    return joint_best(
        [centre + b * (x - centre) for b, x in zip(keep, averages, strict=True)],
        [b / k for b, k in zip(keep, info, strict=True)],
    )


def selection(lost: float) -> float:
    """How far a normal average moves if the lost share was exactly the weakest part.

    A sensitivity check, not a bound: other distributions can move further.
    """
    return NORMAL.pdf(NORMAL.inv_cdf(lost)) / (1 - lost) if 0 < lost < 1 else 0.0


SEPARATED, CLOSE = "separated", "close, stable"
REVERSAL, TIE, UNSUPPORTED = "reversal", "exact tie", "not supported"


def decide(
    averages: list[float], info: list[float], moves: Sequence[float] | None = None
) -> tuple[str, list[int]]:
    """The proposed outcomes in order of precedence, and who leads. Names no winner.

    `moves` is how far lost evidence might shift each average. The leader's moves down while
    everyone else's moves up. The plain average stands in for the fixed alternatives. The joint
    probability is about underlying levels in this model, not about a repeated season.
    """
    if len(averages) < 2 or group(averages, info)[1] == 0:
        return UNSUPPORTED, []  # Nobody to compare with, or no difference beyond chance.
    lead = leaders(balanced(averages, info))
    if moves and any(moves):
        shifted = [
            x + (-m if i in lead else m)
            for i, (x, m) in enumerate(zip(averages, moves, strict=True))
        ]
        if leaders(balanced(shifted, info)) != lead:
            return UNSUPPORTED, lead
    if len(lead) > 1:
        return TIE, lead
    if leaders(averages) != lead:
        return REVERSAL, lead
    return (SEPARATED if chances(averages, info)[lead[0]] >= CONFIDENCE else CLOSE), lead


def pooled(averages: list[float], info: list[float], spread: float = SPREAD) -> list[float]:
    return [x * spread**2 / (spread**2 + 1 / k) for x, k in zip(averages, info, strict=True)]


# Attendance.


def attendance() -> str:
    """Five short records against five long ones. Level never depends on attendance."""
    rules: dict[str, Callable[[list[float], list[float]], list[float]]] = {
        "Total": lambda x, k: [(a + 1) * n for a, n in zip(x, k, strict=True)],
        "Plain average": lambda x, k: x,
        "Pooled average, assumed spread": pooled,
        "Balanced score": balanced,
    }
    worlds = [(low, spread) for low in (10, 20) for spread in (0.0, 0.25, 0.5)]
    rows = [[name] for name in rules]
    lost = [[name] for name in rules]
    rng = random.Random(1)
    for low, spread in worlds:
        info = [low] * 5 + [40] * 5
        short = dict.fromkeys(rules, 0)
        cost = dict.fromkeys(rules, 0.0)
        for _ in range(RUNS):
            levels = [rng.gauss(0.3, spread) for _ in info]
            averages = observe(rng, levels, info)
            for name, rule in rules.items():
                winner = best(rule(averages, info))
                short[name] += winner < 5
                cost[name] += max(levels) - levels[winner]
        for row, extra, name in zip(rows, lost, rules, strict=True):
            row.append(pct(short[name], RUNS))
            extra.append(cost[name] / RUNS)
    heads = [f"{low} v 40, spread {spread}" for low, spread in worlds]
    return (
        table("attendance · share won by the short records (fair 50%)", ["Rule", *heads], rows)
        + "\n"
        + table("attendance_cost · level lost by picking that winner", ["Rule", *heads], lost)
    )


def decisions() -> str:
    """What the proposed checks leave, and who benefits. First five of ten are the short records."""
    runs = RUNS // 2
    split, even = [10.0] * 5 + [40.0] * 5, [30.0] * CANDIDATES
    lost = [3 / (1 / 18 + 2 / 30), *even[1:]]  # One of three fields lost 12 of its 30 records.
    move = [selection(12 / 30) / sqrt(3)] + [0.0] * 9
    cases = (
        ("Equal players, 10 v 40 matches", 0.0, split, 1.0, None, 5),
        ("Same, short records 25% noisier than assumed", 0.0, split, 1.25, None, 5),
        ("Same, short records 20% less noisy", 0.0, split, 0.8, None, 5),
        ("Players differ, 10 v 40 matches", SPREAD, split, 1.0, None, 5),
        ("Equal players, 30 matches, one lost 12 records of one field", 0.0, lost, 1.0, move, 1),
        ("Players differ, same loss", SPREAD, lost, 1.0, move, 1),
    )
    rows = []
    for label, spread, info, noise, moves, special in cases:
        rng = random.Random(20)
        tally = dict.fromkeys((SEPARATED, CLOSE, REVERSAL, UNSUPPORTED), 0)
        first = named = 0
        for _ in range(runs):
            averages = [
                rng.gauss(rng.gauss(0, spread), (noise if i < special else 1) / sqrt(k))
                for i, k in enumerate(info)
            ]
            first += best(balanced(averages, info)) < special
            outcome, lead = decide(averages, info, moves)
            tally[outcome] += 1
            named += outcome in (SEPARATED, CLOSE) and lead[0] < special
        kept = tally[SEPARATED] + tally[CLOSE]
        rows.append(
            [
                label,
                f"{10 * special}%",
                pct(first, runs),
                *(pct(count, runs) for count in tally.values()),
                pct(named, kept),
            ]
        )
    return table(
        "decisions · all checks applied, share going to the short or affected records",
        [
            "Case",
            "Fair share",
            "Share of balanced leads",
            "Separated",
            "Close, stable",
            "Reversal",
            "Not supported",
            "Share of separated or close results",
        ],
        rows,
    )


def uneven() -> str:
    """The balanced score when short records are rare, common, or belong to an equal star."""
    rng = random.Random(2)
    rows = []
    for floor in (5, 10, 20):
        row = [floor]
        for short in (1, 5, 9):
            info = [floor] * short + [40] * (CANDIDATES - short)
            for spread in (0.0, 0.5):
                won = 0
                for _ in range(RUNS):
                    averages = observe(rng, [rng.gauss(0, spread) for _ in info], info)
                    won += best(balanced(averages, info)) < short
                row.append(f"{pct(won, RUNS)} / {10 * short}%")
        twins = [0, 0]
        moved = 0
        info = [floor] * 5 + [40] * 5
        for _ in range(RUNS):
            levels = [0.75, *(rng.gauss(0, SPREAD) for _ in range(8)), 0.75]
            winner = best(balanced(observe(rng, levels, info), info))
            if winner in (0, 9):
                twins[winner == 9] += 1
            # Withdraw one other candidate, chosen without regard to their result.
            averages = observe(rng, [rng.gauss(0, SPREAD) for _ in info], info)
            leader = best(balanced(averages, info))
            gone = rng.choice([i for i in range(CANDIDATES) if i != leader])
            rest = [i for i in range(CANDIDATES) if i != gone]
            again = balanced([averages[i] for i in rest], [info[i] for i in rest])
            moved += rest[best(again)] != leader
        rows.append([*row, pct(twins[0], sum(twins)), pct(moved, RUNS)])
    return table(
        "uneven · balanced score, share won by short records / fair share",
        [
            "Short record",
            *(f"{s} of 10 short, spread {t}" for s in (1, 5, 9) for t in (0.0, 0.5)),
            "Two equal stars, the short one wins (fair 50%)",
            "Leader changes if another candidate withdraws",
        ],
        rows,
    )


def stopping() -> str:
    """One of ten stops playing once their average looks like a winner. Others play 40."""
    rows = []
    for floor in (5, 10, 20, 30):
        row = [floor]
        for spread in (0.0, 0.5):
            rng = random.Random(3)
            plain = fair = 0
            for _ in range(RUNS):
                levels = [rng.gauss(0, spread) for _ in range(CANDIDATES)]
                total, n = 0.0, 0
                while n < 40 and (n < floor or total / n <= 0.45):
                    total += rng.gauss(levels[0], 1)
                    n += 1
                info = [n] + [40] * 9
                averages = [total / n, *observe(rng, levels[1:], info[1:])]
                plain += best(averages) == 0
                fair += best(balanced(averages, info)) == 0
            row += [pct(plain, RUNS), pct(fair, RUNS)]
        rows.append(row)
    return table(
        "stopping · how often a player wins by stopping after a strong run (fair 10%)",
        [
            "Minimum matches",
            "Equal players, plain",
            "Equal players, balanced",
            "Spread 0.5, plain",
            "Spread 0.5, balanced",
        ],
        rows,
    )


def sessions() -> str:
    """Matches come in sessions of five that share a good or bad day. No player is better."""
    size, runs = 5, RUNS // 2
    rows = []
    for share in (0.0, 0.1, 0.2, 0.4):  # Of one appearance's variance, due to the session.
        rng = random.Random(19)
        worth = 1 + (size - 1) * share
        info = [10.0] * 5 + [40.0] * 5
        real = [k / worth for k in info]
        short = [0, 0]
        clear = [0, 0]
        for _ in range(runs):
            averages = observe(rng, [0.0] * CANDIDATES, real)
            for i, used in enumerate((info, real)):
                short[i] += best(balanced(averages, used)) < 5
                clear[i] += max(chances(averages, used)) >= CONFIDENCE
        rows.append([f"{share:.0%}", *(pct(v, runs) for v in (*short, *clear))])
    return table(
        "sessions · ten equal players, 10 v 40 matches in sessions of five",
        [
            "Variance shared within a session",
            "Short records win, ignoring sessions (fair 50%)",
            "Short records win, counting sessions",
            "Falsely separated, ignoring sessions",
            "Falsely separated, counting sessions",
        ],
        rows,
    )


def schedule() -> str:
    """Ten equal players, six or seven per match, changing line-ups. One picks easy matches."""
    runs = RUNS // 10
    rows = []
    for label, picks, ease in (
        ("Plays the easier half, difficulty varies by 0.5", True, 0.5),
        ("Plays the easier half, difficulty varies by 0.2", True, 0.2),
        ("Plays a random half", False, 0.5),
    ):
        rng = random.Random(4)
        won = [0, 0, 0]
        for _ in range(runs):
            level = [rng.gauss(0, ease) for _ in range(40)]
            if picks:
                level.sort(reverse=True)
            sides = [
                rng.sample(range(1, CANDIDATES), 6) + ([0] if match < 20 else [])
                for match in range(40)
            ]
            played = [{p: rng.gauss(e, 1) for p in s} for e, s in zip(level, sides, strict=True)]
            values = [[m[p] for m in played if p in m] for p in range(CANDIDATES)]
            info = [len(v) for v in values]
            averages = [fmean(v) for v in values]
            # Compare with whoever else played in the same match, by alternating least squares.
            own = list(averages)
            for _ in range(12):
                match = [fmean(v - own[p] for p, v in m.items()) for m in played]
                own = [
                    sum(m[p] - e for m, e in zip(played, match, strict=True) if p in m) / info[p]
                    for p in range(CANDIDATES)
                ]
            won[0] += best(averages) == 0
            won[1] += best(balanced(averages, info)) == 0
            won[2] += best(balanced(own, info)) == 0
        rows.append([label, *(pct(w, runs) for w in won)])
    return table(
        "schedule · how often that player leads ten equals (fair 10%)",
        ["One player", "Plain average", "Balanced", "Balanced, against teammates in each match"],
        rows,
    )


# Missing and disputed evidence.


def lost_records() -> str:
    """One of ten lost passing in some of 20 matches. Three equally important fields."""
    rows = []
    for count, which in product((2, 6, 12), ("random", "weakest", "strongest")):
        rng = random.Random(5)
        own = norm = safe = hidden = 0
        shift = selection(count / 20)
        for _ in range(RUNS):
            others = rng.gauss(0, sqrt(2 * (SPREAD**2 + 1 / 20)))
            level = rng.gauss(0, SPREAD)
            passing = [rng.gauss(level, 1) for _ in range(20)]
            if which != "random":
                passing.sort(reverse=which == "strongest")
            seen = passing[count:]
            rival = max(rng.gauss(0, sqrt(3 * (SPREAD**2 + 1 / 20))) for _ in range(9))
            own += others + fmean(seen) > rival
            norm += others + sum(seen) / 20 > rival
            safe += others + fmean(seen) - shift > rival
            hidden += others + fmean(seen) <= rival < others + fmean(seen) + shift
        rows.append([f"{count} {which}", *(pct(v, RUNS) for v in (own, norm, safe, hidden))])
    return table(
        "lost_records · one of ten candidates (fair 10%)",
        [
            "Passing lost, of 20",
            "Leads on readable matches",
            "Leads if lost matches count as the role norm",
            "Still leads if the lost ones were their weakest",
            "Behind, but could lead if the lost ones were their strongest",
        ],
        rows,
    )


def two_sources() -> str:
    """Passing disputed in 12 of 20 matches. Neither source has to be right."""
    n, bad, gap = 20, 12, 1.4
    names = ("Higher source", "Lower source", "Leads under both", "Lost-record test")
    rows = [[name] for name in names]
    for share in (1.0, 0.5, 0.0, -0.5):  # Part of the surplus that is theirs. -0.5: neither.
        rng = random.Random(6)
        won = [0] * 4
        for _ in range(RUNS):
            others = rng.gauss(0, sqrt(2 * (SPREAD**2 + 1 / n)))
            level = rng.gauss(0, SPREAD)
            clean = rng.gauss(level, 1 / sqrt(n - bad))
            true = rng.gauss(level, 1 / sqrt(bad))
            rival = max(rng.gauss(0, sqrt(3 * (SPREAD**2 + 1 / n))) for _ in range(9))
            low = others + (clean * (n - bad) + (true - gap * share) * bad) / n
            high = others + (clean * (n - bad) + (true + gap * (1 - share)) * bad) / n
            won[0] += high > rival
            won[1] += low > rival
            won[2] += min(low, high) > rival
            won[3] += others + clean - selection(bad / n) > rival
        for row, count in zip(rows, won, strict=True):
            row.append(pct(count, RUNS))
    return table(
        "two_sources · how often the disputed candidate leads (fair 10%)",
        ["Treatment", "Surplus is theirs", "Half is", "None is", "Both sources too high"],
        rows,
    )


# Position.

# Attack, use of the ball, defending, saves. What each role's merit shows up in, and the output
# and spread of an ordinary player there, in arbitrary raw units.
ROLES = {
    "forward": ((0.6, 0.25, 0.15, 0), (3.0, 1.0, 0.5, 0), (1.5, 0.6, 0.5, 0)),
    "midfielder": ((1 / 3, 1 / 3, 1 / 3, 0), (1.5, 2.0, 1.5, 0), (1.2, 1.0, 1.0, 0)),
    "defender": ((0.15, 0.25, 0.6, 0), (0.3, 1.2, 2.5, 0), (0.4, 0.6, 1.2, 0)),
    "goalkeeper": ((0, 0.2, 0, 0.8), (0, 0.6, 0, 3.0), (0, 0.4, 0, 1.5)),
}
SQUAD = ["forward"] * 3 + ["midfielder"] * 4 + ["defender"] * 2 + ["goalkeeper"]


def mix(weights: Sequence[float], values: Sequence[float]) -> float:
    size = sqrt(sum(w * w for w in weights))
    return sum(w * v for w, v in zip(weights, values, strict=True)) / size if size else 0.0


def positions() -> str:
    """Can the truly best player win from each role, and what if our assumptions are wrong?"""
    rng = random.Random(7)
    n = 30
    level = (0.4, 0.25, 0.35, 0)  # One weighting for every outfield role.
    cases = (
        "Raw totals, one weighting",
        "Role norms, today's cross-checked fields",
        "Role norms, own club as the norm",
        "Role norms, everything known",
        "Same, but one outfield weighting",
        "Same, but each role's spread is wrong by about 20%",
        "Same, but keepers truly differ half as much",
        "Same, but attack and passing go together, ignored",
    )
    right = {case: dict.fromkeys(ROLES, 0) for case in cases}
    won = {case: dict.fromkeys(ROLES, 0) for case in cases}
    seen_best = {case: dict.fromkeys(ROLES, 0) for case in cases}
    for _ in range(RUNS):
        skills = [[rng.gauss(0, SPREAD) for _ in range(4)] for _ in SQUAD]
        narrow = [
            [k / 2 for k in s] if r == "goalkeeper" else s
            for r, s in zip(SQUAD, skills, strict=True)
        ]
        noise = [[rng.gauss(0, 1 / sqrt(n)) for _ in s] for s in skills]
        error = {role: rng.gauss(1, 0.2) for role in ROLES}
        for case in cases:
            truth = narrow if case.endswith("half as much") else skills
            size = dict.fromkeys(ROLES, 1.0)
            if case.endswith("ignored"):
                truth = [[s[0], 0.5 * s[0] + sqrt(0.75) * s[1], *s[2:]] for s in skills]
                for role, (loads, _, _) in ROLES.items():
                    size[role] = sqrt(1 + loads[0] * loads[1] / sum(w * w for w in loads))
            merit = [mix(ROLES[r][0], s) / size[r] for r, s in zip(SQUAD, truth, strict=True)]
            z = [
                [k + e for k, e in zip(s, extra, strict=True)]
                for s, extra in zip(truth, noise, strict=True)
            ]
            if case.startswith("Raw"):
                values = [
                    sum(m + s * v for m, s, v in zip(ROLES[r][1], ROLES[r][2], row, strict=True))
                    for r, row in zip(SQUAD, z, strict=True)
                ]
            elif "today" in case:
                values = [
                    mix((ROLES[r][0][0], ROLES[r][0][1], 0, 0), row)
                    for r, row in zip(SQUAD, z, strict=True)
                ]
            elif "own club" in case:
                scores = [mix(ROLES[r][0], row) for r, row in zip(SQUAD, z, strict=True)]
                norm = {
                    role: fmean(v for r, v in zip(SQUAD, scores, strict=True) if r == role)
                    for role in ROLES
                }
                values = [v - norm[r] for r, v in zip(SQUAD, scores, strict=True)]
            elif "one outfield" in case:
                values = [
                    mix(ROLES[r][0] if r == "goalkeeper" else level, row)
                    for r, row in zip(SQUAD, z, strict=True)
                ]
            else:
                scale = error if "20%" in case else dict.fromkeys(ROLES, 1.0)
                values = [
                    mix(ROLES[r][0], row) / max(scale[r], 0.2)
                    for r, row in zip(SQUAD, z, strict=True)
                ]
            leader, winner = best(merit), best(values)
            seen_best[case][SQUAD[leader]] += 1
            right[case][SQUAD[leader]] += leader == winner
            won[case][SQUAD[winner]] += 1
    return table(
        "positions · how often the truly best player wins, by that player's role",
        ["Method", *ROLES, "Awards won F/M/D/K (head count 30/40/20/10)"],
        [
            [
                case,
                *(pct(right[case][r], seen_best[case][r]) for r in ROLES),
                "/".join(pct(won[case][r], RUNS)[:-1] for r in ROLES),
            ]
            for case in cases
        ],
    )


def role_norms() -> str:
    """Norms from few outside players, with errors in both their average and their spread."""
    rng = random.Random(8)
    norms, awards = max(2, RUNS // 33), 60
    rows = []
    for people, matches in ((10, 10), (30, 10), (30, 1), (107, 1), (300, 1), (None, 0)):
        right = 0
        shares = []
        for _ in range(norms):
            offset, scale = {}, {}
            for role in ROLES:
                if people is None:
                    offset[role], scale[role] = 0.0, 1.0
                    continue
                offset[role] = rng.gauss(0, sqrt((SPREAD**2 + 1 / matches) / people))
                # Usual large-sample error of a standard deviation, by person.
                scale[role] = max(0.3, rng.gauss(1, 1 / sqrt(2 * people)))
            forwards = 0
            for _ in range(awards):
                levels = [rng.gauss(0, SPREAD) for _ in SQUAD]
                averages = observe(rng, levels, [30] * CANDIDATES)
                winner = best(
                    [(a - offset[r]) / scale[r] for a, r in zip(averages, SQUAD, strict=True)]
                )
                right += winner == best(levels)
                forwards += SQUAD[winner] == "forward"
            shares.append(forwards / awards)
        p = fmean(shares)  # Remove the part caused by simulating a limited number of awards.
        swing = sqrt(max(0.0, pstdev(shares) ** 2 - p * (1 - p) / awards))
        rows.append(
            [people or "known", matches, pct(right, norms * awards), f"±{100 * swing:.0f} points"]
        )
    return table(
        "role_norms · what the size of the outside group buys",
        ["People per role", "Matches each", "Truly best wins", "Forwards' share (fair 30%)"],
        rows,
    )


def mislabelled() -> str:
    """An average forward against nine rivals of varying level. Everyone plays 30 matches."""
    rng = random.Random(9)
    n = 30
    _, output, output_spread = ROLES["forward"]
    rows = []
    for name, used in (("Cross-checked fields only", (1, 1, 0, 0)), ("All fields", (1, 1, 1, 0))):
        won = {("forward", 0): 0, ("defender", 0): 0, ("defender", 1): 0}
        for _ in range(RUNS):
            rivals = max(rng.gauss(0, sqrt(SPREAD**2 + 1 / n)) for _ in range(9))
            made = [
                m + s * rng.gauss(0, 1 / sqrt(n))
                for m, s in zip(output, output_spread, strict=True)
            ]
            for label, capped in won:
                loads, mean, spread = ROLES[label]
                z = [(o - m) / s if s else 0.0 for o, m, s in zip(made, mean, spread, strict=True)]
                if capped:
                    z = [max(-2.0, min(2.0, v)) for v in z]
                weights = [w * u for w, u in zip(loads, used, strict=True)]
                won[label, capped] += mix(weights, z) > rivals
        rows.append([name, *(pct(count, RUNS) for count in won.values())])
    return table(
        "mislabelled · how often an average forward wins",
        ["Evidence", "Listed correctly", "Listed as a defender", "Same, differences capped at 2"],
        rows,
    )


def adaptability() -> str:
    """Two equal players. One covers another role in 10 of 30 matches, at a cost of 0.3."""
    rng = random.Random(10)
    cost, gap = 0.3, 1.0  # The other role's ordinary output is 1.0 lower on these statistics.
    names = (
        "Judged against their usual role",
        "Judged against the role played",
        "Role played, cost of unfamiliarity known",
        "Role played, plus 0.1 per role covered",
    )
    won = [0] * len(names)
    for _ in range(RUNS):
        away = rng.gauss(-cost, 1 / sqrt(10))
        played = (20 * rng.gauss(0, 1 / sqrt(20)) + 10 * away) / 30
        rival = rng.gauss(0, 1 / sqrt(30))
        for i, value in enumerate((played - gap / 3, played, played + cost / 3, played + 0.2)):
            won[i] += value > rival
    return table(
        "adaptability · one of two equal players covers a second role (fair 50%)",
        ["Treatment", "They finish ahead"],
        [[name, pct(count, RUNS)] for name, count in zip(names, won, strict=True)],
    )


def double_counting() -> str:
    """Three equal skills. Shooting enters once, or as goals, shots and shots on target."""
    rng = random.Random(11)
    names = ("One credit per action", "Three overlapping shooting counts")
    tally = [[0, 0], [0, 0]]
    for _ in range(RUNS):
        skills = [[rng.gauss(0, SPREAD) for _ in range(3)] for _ in range(CANDIDATES)]
        seen = [observe(rng, s, [30] * 3) for s in skills]
        winners = (
            best([fmean(s) for s in seen]),
            best([(3 * s[0] + s[1] + s[2]) / 5 for s in seen]),
        )
        for entry, winner in zip(tally, winners, strict=True):
            entry[0] += winner == best([fmean(s) for s in skills])
            entry[1] += winner == best([s[0] for s in skills])
    return table(
        "double_counting · ten candidates, three equally important skills",
        ["Method", "Truly best wins", "Best shooter wins"],
        [[name, *(pct(c, RUNS) for c in t)] for name, t in zip(names, tally, strict=True)],
    )


# Consistency and context.


def consistency() -> str:
    """Records with the same average of 0.5 over 30 matches, and one worse record with peaks."""
    rng = random.Random(12)

    def peaks(_: int) -> float:
        return rng.gauss(4.1 if rng.random() < 0.1 else 0.1, 0.8)

    records: dict[str, Callable[[int], float]] = {
        "streaky, same average": lambda i: rng.gauss(0.5, 1.5),
        "half brilliant, half ordinary, same average": lambda i: rng.gauss(1.0 * (i < 15), 0.8),
        "rare peaks, same average": peaks,
        "rare peaks, lower average": lambda i: peaks(i) - 0.3,
    }

    def cap(limit: float) -> Callable[[list[float]], float]:
        return lambda v: fmean(max(-limit, min(limit, x)) for x in v)

    rules = {
        "Average": fmean,
        "Average, matches capped at 3": cap(3),
        "Average, matches capped at 2": cap(2),
        "Average, matches capped at 1.5": cap(1.5),
        "Median": median,
        "Average minus half the variation": lambda v: fmean(v) - 0.5 * pstdev(v),
    }
    won = {name: dict.fromkeys(records, 0) for name in rules}
    runs = RUNS // 2
    for _ in range(runs):
        steady = [rng.gauss(0.5, 0.8) for _ in range(30)]
        for other, draw in records.items():
            values = [draw(i) for i in range(30)]
            for name, rule in rules.items():
                won[name][other] += rule(steady) > rule(values)
    return table(
        "consistency · how often a steady 0.5 finishes ahead of",
        ["Summary", *records],
        [[name, *(pct(c, runs) for c in counts.values())] for name, counts in won.items()],
    )


def capping() -> str:
    """Capping shifts the norm of rare actions unless the norm is measured after the cap."""
    rows = []
    for rate in (0.05, 0.1, 0.3, 0.5):
        spread = sqrt(rate * (1 - rate))
        done, not_done = min(2.0, (1 - rate) / spread), max(-2.0, -rate / spread)
        middle = rate * done + (1 - rate) * not_done
        rows.append([f"{rate:.0%}", middle, "0.00"])
    return table(
        "capping · average difference of an exactly ordinary player, capped at 2",
        ["Matches with the action", "Norm measured before the cap", "Norm measured after the cap"],
        rows,
    )


def decisive() -> str:
    """One of ten equal players has 6 decisive matches among 30."""
    rng = random.Random(13)
    rows = []
    for weight in (1.0, 1.5, 2.0, 3.0):
        used = (6 * weight + 24) ** 2 / (6 * weight**2 + 24)
        info = [used] + [30.0] * 9
        plain = fair = bonus = picked = 0
        upset = [0, 0, 0]
        for _ in range(RUNS):
            heavy = [rng.gauss(0, 1) for _ in range(6)]
            rest = rng.gauss(0, sqrt(24))
            average = (weight * sum(heavy) + rest) / (6 * weight + 24)
            rivals = observe(rng, [0.0] * 9, [30] * 9)
            top = max(rivals)
            plain += average > top
            fair += best(balanced([average, *rivals], info)) == 0
            # Extra credit only for good matches, or only once the player did well in them.
            bonus += (sum(heavy) + rest) / 30 + (weight - 1) * sum(
                h > 0.5 for h in heavy
            ) / 30 > top
            w = [weight if h > 0 else 1.0 for h in heavy]
            picked += (sum(a * b for a, b in zip(w, heavy, strict=True)) + rest) / (
                sum(w) + 24
            ) > top
            hero = [rng.gauss(3 if i < 3 else -0.3, 1) for i in range(30)]
            solid = [rng.gauss(0.5, 1) for _ in range(30)]
            for i, cap in enumerate((99, 3, 2)):
                gap = [
                    max(-cap, min(cap, x)) - max(-cap, min(cap, y))
                    for x, y in zip(hero, solid, strict=True)
                ]
                upset[i] += weight * sum(gap[:3]) + sum(gap[3:]) > 0
        rows.append([weight, used, *(pct(c, RUNS) for c in (plain, fair, bonus, picked, *upset))])
    return table(
        "decisive · one of ten equal players has 6 decisive matches of 30 (fair 10%)",
        [
            "Weight",
            "Matches' worth of evidence",
            "Plain average",
            "Balanced on that evidence",
            "Bonus for good ones only",
            "Labelled decisive after playing well",
            "Three heroic matches beat a far better season",
            "Same, matches capped at 3",
            "Same, matches capped at 2",
        ],
        rows,
    )


def context() -> str:
    """Two equal players over 30 matches. One was present for the three promotion matches."""
    rng = random.Random(14)
    names = (
        "No context",
        "Decisive weight 2",
        "Decisive weight 2, plus a trophy bonus scaled by those matches",
        "Same, all context together limited to 0.05",
        "Trophy bonus for taking part",
    )
    won = [0] * len(names)
    for _ in range(RUNS):
        finals, rest = rng.gauss(0, sqrt(3)), rng.gauss(0, sqrt(27))
        rival = rng.gauss(0, 1 / sqrt(30))
        base = (finals + rest) / 30
        weighted = (2 * finals + rest) / 33
        both = weighted + 0.2 * max(0.0, finals / 3)
        limited = base + max(-0.05, min(0.05, both - base))
        for i, value in enumerate((base, weighted, both, limited, base + 0.1)):
            won[i] += value > rival
    return table(
        "context · how often the player who was present finishes ahead (fair 50%)",
        ["Treatment", "Finishes ahead"],
        [[name, pct(count, RUNS)] for name, count in zip(names, won, strict=True)],
    )


# Deciding.


def separation() -> str:
    """How often a leader is jointly separated, and how often that is right."""
    runs = RUNS // 5
    rows = []
    for spread, n in product((0.0, 0.25, 0.5), (8, 20, 40)):
        rng = random.Random(15)
        info = [n] * CANDIDATES
        right = clear = clear_right = pairwise = size = flat = 0
        for _ in range(runs):
            levels = [rng.gauss(0, spread) for _ in info]
            averages = observe(rng, levels, info)
            flat += group(averages, info)[1] == 0
            chance = chances(averages, info)
            lead = best(averages)
            hit = spread > 0 and lead == best(levels)
            right += hit
            if chance[lead] >= CONFIDENCE:
                clear += 1
                clear_right += hit
            ordered = sorted(averages)
            keep = SPREAD**2 / (SPREAD**2 + 1 / n)
            gap = keep * (ordered[-1] - ordered[-2]) / sqrt(2 * keep / n)
            pairwise += NORMAL.cdf(-gap) < 1 - CONFIDENCE
            total = 0.0
            for value in sorted(chance, reverse=True):
                total += value
                size += 1
                if total >= CONFIDENCE:
                    break
        rows.append(
            [
                spread,
                n,
                pct(right, runs) if spread else "no best player",
                pct(flat, runs),
                size / runs,
                pct(pairwise, runs),
                pct(clear, runs),
                pct(clear_right, clear) if spread else "-",
            ]
        )
    return table(
        f"separation · ten candidates, joint probability of at least {CONFIDENCE:.0%}",
        [
            "True spread",
            "Matches each",
            "Leader is truly best",
            "No difference beyond chance",
            "Players needed to cover the best",
            "Called clear by the first proposal",
            "Separated now",
            "Separated leader is truly best",
        ],
        rows,
    )


def weights() -> str:
    """Three equal skills. Test every corner of a range around equal weights, not random draws."""
    ranges = {"±5%": 0.05, "±10%": 0.1, "±20%": 0.2, "0.2 to 0.5": 0.15 / 0.35}
    rows = []
    for n in (8, 20, 40):
        rng = random.Random(16)
        steady = dict.fromkeys(ranges, 0)
        replayed = 0
        for _ in range(RUNS // 2):
            skills = [[rng.gauss(0, SPREAD) for _ in range(3)] for _ in range(CANDIDATES)]
            season, replay = ([observe(rng, s, [n] * 3) for s in skills] for _ in range(2))

            def lead(seen: list[list[float]], w: Sequence[float]) -> int:
                return best([sum(a * b for a, b in zip(w, s, strict=True)) for s in seen])

            middle = lead(season, (1, 1, 1))
            for name, width in ranges.items():
                corners = product((1 - width, 1 + width), repeat=3)
                steady[name] += all(lead(season, corner) == middle for corner in corners)
            replayed += lead(replay, (1, 1, 1)) == middle
        runs = RUNS // 2
        rows.append([n, *(pct(c, runs) for c in steady.values()), pct(replayed, runs)])
    return table(
        "weights · how often one player leads at every corner of the range",
        ["Matches each", *ranges, "New matches, same weights"],
        rows,
    )


def combined() -> str:
    """Both versions with one unusual candidate of ten. Leaves out the cap and norm errors."""
    labels = {
        "ordinary": "Nothing unusual, 30 matches each",
        "short": "Plays 10 matches, others 30",
        "stops": "Stops after a strong run of 10 or more",
        "random": "Loses 12 passing records at random",
        "weakest": "Loses the 12 weakest passing records",
        "decisive": "Has 6 decisive matches at weight 3",
        "pads": "Pads one count by one normal spread",
    }

    def season(rng: random.Random, kind: str, skills: list[float]) -> tuple[list[float], ...]:
        """Field averages, evidence per field, and the move if lost records were weakest."""
        if kind == "ordinary":
            return observe(rng, skills, [30.0] * 3), [30.0] * 3, [0.0] * 3
        fields = [[rng.gauss(k, 1) for _ in range(30)] for k in skills]
        if kind == "short":
            fields = [f[:10] for f in fields]
        elif kind == "stops":
            for n in range(10, 31):
                if sum(sum(f[:n]) for f in fields) / n / sqrt(3) > 0.45 or n == 30:
                    fields = [f[:n] for f in fields]
                    break
        elif kind == "weakest":
            fields[0] = sorted(fields[0])[12:]
        elif kind == "random":
            fields[0] = fields[0][12:]
        elif kind == "pads":
            fields[0] = [v + 1 for v in fields[0]]
        if kind == "decisive":
            means = [(3 * sum(f[:6]) + sum(f[6:])) / 42 for f in fields]
            return means, [42**2 / (6 * 9 + 24)] * 3, [0.0] * 3
        lost = [selection(12 / 30) if kind in ("random", "weakest") else 0.0, 0.0, 0.0]
        return [fmean(f) for f in fields], [float(len(f)) for f in fields], lost

    runs = RUNS // 2
    rows = []
    for kind, label in labels.items():
        row = [label]
        for spread in (0.0, SPREAD):
            rng = random.Random(17)
            first = revised = stands = 0
            for _ in range(runs):
                seasons = [
                    season(
                        rng,
                        kind if i == 0 else "ordinary",
                        [rng.gauss(0, spread) for _ in range(3)],
                    )
                    for i in range(CANDIDATES)
                ]
                averages = [sum(means) / sqrt(3) for means, _, _ in seasons]
                info = [3 / sum(1 / k for k in used) for _, used, _ in seasons]
                worst = averages[0] - sum(seasons[0][2]) / sqrt(3)
                first += best(averages) == 0
                leads = best(balanced(averages, info)) == 0
                revised += leads
                stands += leads and best(balanced([worst, *averages[1:]], info)) == 0
            row += [pct(first, runs), pct(revised, runs), pct(stands, runs)]
        rows.append(row)
    heads = ("First proposal", "Revised, leads", "Revised, lead stands")
    return table(
        "combined · how often the unusual candidate wins (fair 10%)",
        ["One candidate", *(f"{h}, {w}" for w in ("equal players", "spread 0.5") for h in heads)],
        rows,
    )


def reliability_plan() -> str:
    """How precisely stored matches can show the reliability of one appearance, if truly 0.2."""
    rng = random.Random(18)
    rows = []
    for people, n in ((10, 10), (10, 40), (10, 100), (50, 10), (100, 5)):
        found = []
        for _ in range(RUNS):
            freedom = people - 1, people * (n - 1)
            between = (1 + n * SPREAD**2) * rng.gammavariate(freedom[0] / 2, 2) / freedom[0]
            within = rng.gammavariate(freedom[1] / 2, 2) / freedom[1]
            signal = max(0.0, (between - within) / n)
            found.append(signal / (signal + within))
        found.sort()
        rows.append([people, n, found[RUNS // 20], found[RUNS // 2], found[-RUNS // 20]])
    return table(
        "reliability_plan · estimates of a true reliability of 0.20",
        ["People", "Matches each", "Lowest 5%", "Middle", "Highest 5%"],
        rows,
    )


SCENARIOS = {
    f.__name__: f
    for f in (
        combined,
        attendance,
        decisions,
        uneven,
        sessions,
        stopping,
        schedule,
        lost_records,
        two_sources,
        positions,
        role_norms,
        mislabelled,
        adaptability,
        double_counting,
        consistency,
        capping,
        decisive,
        context,
        separation,
        weights,
        reliability_plan,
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
