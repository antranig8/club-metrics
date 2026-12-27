"""Report what the stored matches can and cannot support yet. Read-only, private output.

Answers the Phase 3B questions that need no new captures (docs/phase-3b.md): how reliable one
appearance is, who loses evidence, how many outside players each role has, and how much of the
season is stored. It names nobody, compares no players and changes no status.

    uv run --frozen python scripts/evidence_readiness.py > private/readiness.json
"""

import hashlib
import json
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable
from math import ceil
from statistics import fmean, pstdev
from typing import Any

from app.config import Settings
from app.db.models import ClubSnapshot
from app.db.session import make_engine
from app.judging.classification import category
from app.judging.evidence import configured_club
from app.judging.statistics import CATALOGUE, FINGERPRINT, VERIFIED, total
from app.judging.validation import Row, _matches, _sides
from sqlalchemy import Engine, select
from sqlalchemy.orm import Session

NOTICE = (
    "Private and exploratory. Reliability is the share of variance between people, from one-way "
    "variance components on role-standardized outfield values. It includes lasting attribution "
    "errors, so a high value is no proof of skill. Few people and matches make it imprecise."
)
# People seen once who fix a role average as well as 30 people seen ten times, if one
# appearance has a reliability of 0.2. A planning input, not a requirement.
PLANNED_PEOPLE = 107
Observation = tuple[str, str, float]  # Person, match, value.


def reliability(values: Iterable[Observation]) -> float | None:
    """Between-person share of variance. People seen once are left out."""
    people = defaultdict(list)
    for person, _, value in values:
        people[person].append(value)
    groups = [v for v in people.values() if len(v) > 1]
    n, k = sum(map(len, groups)), len(groups)
    if k < 3:
        return None
    centre = sum(map(sum, groups)) / n
    within = sum((x - fmean(v)) ** 2 for v in groups for x in v) / (n - k)
    between = sum(len(v) * (fmean(v) - centre) ** 2 for v in groups) / (k - 1)
    size = (n - sum(len(v) ** 2 for v in groups) / n) / (k - 1)
    signal = max(0.0, (between - within) / size)
    return signal / (signal + within) if signal + within else None


def left_out(values: list[Observation], key: int) -> list[float] | None:
    """Lowest and highest estimate when one person or one match is removed."""
    found = [reliability(v for v in values if v[key] != unit) for unit in {v[key] for v in values}]
    kept = [f for f in found if f is not None]
    return [round(min(kept), 2), round(max(kept), 2)] if kept else None


def standardized(
    rows: list[Row], value: Callable[[Row], float | None], own: str
) -> list[Observation]:
    """Our players' outfield values, against everyone who played that role in these matches."""
    roles = defaultdict(list)
    for row in rows:
        if row.role not in ("goalkeeper", "unknown") and (x := value(row)) is not None:
            roles[row.role].append((row, x))
    result = []
    for pairs in roles.values():
        middle, spread = fmean(x for _, x in pairs), pstdev(x for _, x in pairs)
        result += [
            (row.player_id, row.match_id, (x - middle) / (spread or 1))
            for row, x in pairs
            if row.club_id == own
        ]
    return result


def measures() -> dict[str, Callable[[Row], float | None]]:
    def rating(row: Row) -> float | None:
        try:
            return float(row.raw["rating"])
        except (KeyError, TypeError, ValueError):
            return None

    found: dict[str, Callable[[Row], float | None]] = {"ea_rating": rating}
    for s in CATALOGUE:
        if s.status in (VERIFIED, "named_only"):
            found[s.name] = lambda row, field=s.named: row.named(field)
        elif s.name == "interceptions":
            found[s.name] = lambda row, codes=s.codes: (
                total(row.events, codes) if row.events else None
            )
    return found


def readiness(rows: list[Row], own: str, matches: int) -> dict[str, Any]:
    played = [row for row in rows if row.participation.statistics != "withheld"]
    cohorts = {
        "all_readable_rows": played,
        "reconciled_rows_only": [r for r in played if r.participation.statistics == "reconciled"],
    }
    estimates: dict[str, Any] = {}
    for name, value in measures().items():
        estimates[name] = {}
        for cohort, chosen in cohorts.items():
            values = standardized(chosen, value, own)
            estimate = reliability(values)
            estimates[name][cohort] = {
                "rows": len(values),
                "people": len({v[0] for v in values}),
                "estimate": None if estimate is None else round(estimate, 2),
                "without_one_person": left_out(values, 0),
                "without_one_match": left_out(values, 1),
            }
    ours = [row for row in rows if row.club_id == own]
    people = defaultdict(Counter)
    for row in ours:
        people[row.player_id][row.participation.statistics] += 1
    outside = defaultdict(Counter)
    for row in rows:
        if row.club_id != own:
            outside[row.role][row.player_id] += 1
    return {
        "matches": matches,
        "our_rows_by_role": Counter(row.role for row in ours),
        "reliability": estimates,
        "lost_evidence": {
            "by_role": {
                role: Counter(r.participation.statistics for r in ours if r.role == role)
                for role in sorted({r.role for r in ours})
            },
            # One entry per person, unlabelled: rows that are not reconciled, and all rows.
            "by_person": sorted(
                [total_rows - states["reconciled"], total_rows]
                for states in people.values()
                if (total_rows := sum(states.values()))
            ),
        },
        "outside_players": {
            role: {
                "people": len(seen),
                "seen_more_than_once": sum(count > 1 for count in seen.values()),
                "matches_for_planned_people": ceil(PLANNED_PEOPLE * matches / len(seen)),
            }
            for role, seen in sorted(outside.items())
        },
    }


def report(engine: Engine, settings: Settings) -> dict[str, Any]:
    club_id = configured_club(engine, settings)
    with Session(engine.execution_options(isolation_level="REPEATABLE READ")) as session:
        competitive = [
            match
            for match in _matches(session, club_id).values()
            if category(match.api_match_type, match.raw).value in ("league", "playoff")
        ]
        rows = [row for match in competitive for side in _sides(match).values() for row in side]
        season = session.scalars(
            select(ClubSnapshot)
            .where(
                ClubSnapshot.club_id == club_id,
                ClubSnapshot.source_endpoint == "currentSeasonLeaderboard/search",
            )
            .order_by(ClubSnapshot.observed_at.desc(), ClubSnapshot.id.desc())
            .limit(1)
        ).first()
        return {
            "notice": NOTICE,
            "statistics_catalogue": FINGERPRINT,
            "input_fingerprint": hashlib.sha256(
                json.dumps(sorted([m.ea_match_id, m.content_hash] for m in competitive)).encode()
            ).hexdigest(),
            **readiness(rows, settings.ea_club_id, len(competitive)),
            "continuity": {
                "first_stored": min((m.played_at for m in competitive), default=None),
                "last_stored": max((m.played_at for m in competitive), default=None),
                # The counter's scope is EA's current season. Stored matches may span seasons.
                "league_matches_stored": sum(
                    m.api_match_type == "leagueMatch" for m in competitive
                ),
                "season_games_reported": season.games_played if season else None,
                "reported_at": season.last_observed_at if season else None,
            },
        }


def main() -> None:
    settings = Settings()
    engine = make_engine(settings.database_url.get_secret_value())
    print(json.dumps(report(engine, settings), indent=2, default=str))


if __name__ == "__main__":
    main()
