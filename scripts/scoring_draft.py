"""Try the draft scoring rules on invented players. Results: docs/scoring-rules-draft.md.

The shares are proposals awaiting the owner. Nothing here reads a database or a real match, and
the method accepts only `synthetic-` identifiers.

    uv run --frozen python scripts/scoring_draft.py
"""

import importlib.util
import random
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from app.judging.method import Rules, resolve

RUNS = 500  # Standard error of a percentage: at most 2.3 points.
PARTS = ("goals", "assists", "passing", "defending", "goalkeeping")
SHARES = {
    "forward": (45, 30, 15, 10, 0),
    "midfielder": (20, 30, 25, 25, 0),
    "defender": (5, 10, 25, 60, 0),
    "goalkeeper": (0, 0, 15, 0, 85),
}
LIMITS = {
    "match_cap": 3,
    "slump_weight": 0.5,
    "decisive_weight": 1.5,
    "context_limit": 0.1,
    "cover_limit": 0.05,
    "achievement_limit": 0.05,
    "shared_limit": 0.15,
}

# A copy of the generator, because the draft replaces the parts of its invented matches.
_spec = importlib.util.spec_from_file_location(
    "scoring_draft_base", Path(__file__).with_name("synthetic_method.py")
)
base = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(base)
base.STATISTICS, base.ROLES = PARTS, SHARES


def draft() -> Rules:
    typical = {"expected": base.EXPECTED, "spread": base.BETWEEN, "error": 0}
    return base.rules(
        roles={
            role: {
                part: {"family": part, "weight": share, **typical}
                for part, share in zip(PARTS, shares, strict=True)
                if share
            }
            for role, shares in SHARES.items()
        },
        **LIMITS,
    )


def try_out(matches: int, equal: bool = False, runs: int = RUNS) -> dict[str, float]:
    """Percentages over invented seasons in which everyone plays and everything is readable."""
    found, chosen = Counter(), draft()
    for seed in range(runs):
        rng = random.Random(seed)
        levels = base.EQUAL if equal else base.different(rng)
        decision = resolve(base.squad(rng, levels, matches), chosen, [])
        merit = {int(p.removeprefix("synthetic-")): a.merit for p, a in decision.players.items()}
        shown = sorted(merit, key=merit.__getitem__, reverse=True)
        true = sorted(merit, key=levels.__getitem__, reverse=True)
        found[f"{base.SQUAD[shown[0]]} shown first"] += 1
        found["first place separated"] += decision.outcome == "separated"
        if not equal:
            found["shown first is truly best"] += shown[0] == true[0]
            found["shown first is truly in the top three"] += shown[0] in true[:3]
    return {name: round(100 * n / runs, 1) for name, n in sorted(found.items())}


def main() -> None:
    cases = [(100, False), (60, False), (24, False), (24, True), (8, False)]
    with ProcessPoolExecutor() as pool:
        for (matches, equal), found in zip(
            cases, pool.map(try_out, *zip(*cases, strict=True)), strict=True
        ):
            print(f"\n{matches} matches each, {'equal' if equal else 'differing'} players")
            for name, share in found.items():
                print(f"  {name}: {share}%")


if __name__ == "__main__":
    main()
