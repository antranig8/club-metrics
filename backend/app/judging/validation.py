"""Test the statistics catalogue against stored matches and the owner's in-game screens.

The report counts agreement and lists every failure. It never changes a status. Matches played
before a statistic was declared are exploratory; later ones test it. Exact pairs where both
sides are zero are counted apart, because they say nothing about what a code means.
"""

import json
from collections import Counter, defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from sqlalchemy import Engine, select
from sqlalchemy.orm import Session

from app.db.models import Club, ClubMatch, ClubSnapshot, Match
from app.ea.events import parse_events
from app.ea.parsing import to_count
from app.judging.observations import PlayerScreen, usable_observation
from app.judging.participation import Participation, assess, human_players, match_clock
from app.judging.statistics import CATALOGUE, DECLARED, FINGERPRINT, total

NOTICE = (
    "Private. Evidence about statistics, not players. Exploratory matches were available when the "
    "catalogue was written. Only fresh matches test it. Rows from one match are not independent. "
    "Agreement between two EA sources does not show what the game displayed."
)

# Relations between codes within one player's match. Each could have failed.
IDENTITIES = (
    ((217,), "=", (13, 18)),
    ((218,), "=", (14, 19, 47, 167)),
    ((157,), "=", (36, 37)),
    ((219,), "=", (99, 100, 101, 102, 103)),
    ((215, 153), "=", (24, 26, 28, 36)),
    ((24, 26, 28, 36), "=", (30, 32, 34)),
    ((25, 27, 29, 37), "=", (31, 33, 35)),
    ((164,), "=", (229, 230)),
    ((214,), "<=", (217,)),
    ((118,), "<=", (11,)),
    ((118,), "<=", (152,)),
    ((203,), "<=", (4,)),
    ((112,), "<=", (174,)),
    ((158,), "<=", (164,)),
)


@dataclass(frozen=True)
class Row:
    match_id: str
    club_id: str
    player_id: str
    played_at: datetime
    raw: dict[str, Any]
    events: Counter[int] | None
    participation: Participation

    @property
    def role(self) -> str:
        position = self.raw.get("pos")
        return position if isinstance(position, str) and position else "unknown"

    def named(self, key: str) -> int | None:
        return to_count(self.raw.get(key))


def validation_report(engine: Engine, club_id: int) -> dict[str, Any]:
    with Session(engine.execution_options(isolation_level="REPEATABLE READ")) as session:
        matches = _matches(session, club_id)
        screens = _screens(session, club_id)
    fresh = {match_id: match.played_at >= DECLARED for match_id, match in matches.items()}
    return {
        "notice": NOTICE,
        "statistics_catalogue": FINGERPRINT,
        "declared": DECLARED,
        "stored": {
            label: _stored_checks([m for i, m in matches.items() if fresh[i] is wanted])
            for label, wanted in (("exploratory", False), ("fresh", True))
        },
        "screens": _screen_checks(matches, screens),
    }


def _matches(session: Session, club_id: int) -> dict[str, Match]:
    rows = session.scalars(
        select(Match)
        .join(ClubMatch, ClubMatch.match_id == Match.id)
        .where(ClubMatch.club_id == club_id)
        .order_by(Match.played_at, Match.id)
    )
    return {match.ea_match_id: match for match in rows}


def _sides(match: Match) -> dict[str, list[Row]]:
    """Everyone who played, on both sides, by club."""
    squads = match.raw.get("players")
    clock = match_clock(match.raw)
    sides: dict[str, list[Row]] = {}
    for club_id, squad in squads.items() if isinstance(squads, dict) else ():
        for player_id, raw in squad.items() if isinstance(squad, dict) else ():
            if not isinstance(raw, dict):
                continue
            row = Row(
                *(match.ea_match_id, club_id, player_id, match.played_at),
                *(raw, parse_events(raw), assess(raw, clock)),
            )
            if row.participation.status == "played":
                sides.setdefault(club_id, []).append(row)
    return sides


def agreement(pairs: Iterable[tuple[int | None, int | None]]) -> dict[str, int]:
    counts = {"exact": 0, "nonzero": 0, "both_zero": 0, "unknown": 0}
    for left, right in pairs:
        if left is None or right is None:
            counts["unknown"] += 1
        elif left == right == 0:
            counts["both_zero"] += 1
        else:
            counts["nonzero"] += 1
            counts["exact"] += left == right
    return counts


def _stored_checks(matches: list[Match]) -> dict[str, Any]:
    sides = [(match, _sides(match)) for match in matches]
    rows = [row for _, clubs in sides for side in clubs.values() for row in side]
    sources: dict[str, dict[str, Any]] = {}
    for statistic in CATALOGUE:
        if statistic.named and statistic.codes:
            grouped = defaultdict(list)
            for row in rows:
                counted = total(row.events, statistic.codes) if row.events else None
                grouped[row.participation.statistics].append((row.named(statistic.named), counted))
            sources[statistic.name] = {k: agreement(v) for k, v in sorted(grouped.items())}
    return {
        "matches": len(matches),
        "rows_by_role": _by_role(rows, lambda row: row.participation.statistics),
        # EA's named field against its own events, by the state of the row.
        "named_fields": sources,
        "identities": {
            f"{'+'.join(map(str, left))} {relation} {'+'.join(map(str, right))}": _identity(
                rows, left, relation, right
            )
            for left, relation, right in IDENTITIES
        },
        "sides": _side_checks(sides),
        # How often each code-based statistic is nonzero, by role. Rare ones need more matches.
        "nonzero_rows": {
            statistic.name: _by_role(
                [row for row in rows if row.events and total(row.events, statistic.codes)]
            )
            for statistic in CATALOGUE
            if statistic.codes
        },
    }


def _by_role(rows: list[Row], key=None) -> dict[str, Any]:
    if key is None:
        return Counter(row.role for row in rows)
    grouped: dict[str, Counter[str]] = defaultdict(Counter)
    for row in rows:
        grouped[row.role][key(row)] += 1
    return dict(sorted(grouped.items()))


def _identity(rows: list[Row], left, relation: str, right) -> dict[str, int]:
    held = tested = 0
    for row in rows:
        if row.events is None:
            continue
        a, b = total(row.events, left), total(row.events, right)
        if a or (relation == "=" and b):
            tested += 1
            held += a == b if relation == "=" else a <= b
    return {"held": held, "tested": tested}


def _side_checks(sides: list[tuple[Match, dict[str, list[Row]]]]) -> dict[str, Any]:
    """Checks on whole teams, which see what no single row can."""
    inflated: dict[str, Counter[int]] = defaultdict(Counter)
    score, assists, fouls, penalties = [], [], [], []
    for match, clubs in sides:
        for club_id, side in clubs.items():
            states = Counter(row.participation.statistics for row in side)
            people = human_players(match.raw, club_id)
            if states["withheld"]:
                kind = "someone_withheld"
            elif people is None:
                kind = "unknown_headcount"
            else:
                kind = "eleven_people" if people == 11 else "with_ai_players"
            inflated[kind][states["inflated"]] += 1

            if any(row.events is None for row in side):
                continue
            goals = to_count(_dict(_dict(match.raw.get("clubs")).get(club_id)).get("goals"))
            # An inflated row contributes its named total: the person's goals plus the surplus.
            scored = [
                row.named("goals")
                if row.participation.statistics == "inflated"
                else row.events[214]
                for row in side
            ]
            score.append((goals, None if None in scored else sum(scored)))
            assists.append(_count(side, 115) <= _count(side, 11))
            other = next((team for club, team in clubs.items() if club != club_id), None)
            if other and all(row.events is not None for row in other):
                fouls.append((_count(side, 2, 3), _count(other, 4)))
                penalties.append((_count(side, 94), _count(other, 203)))
    return {
        # Expected: one inflated row per side with AI players, none in a full human side.
        "inflated_rows_per_side": dict(sorted(inflated.items())),
        # The score should equal people's goals plus the inflated row's surplus. Own goals break it.
        "score_explained": agreement(score),
        "second_assists_within_assists": {"held": sum(assists), "tested": len(assists)},
        # AI players have no rows, so these can differ in either direction.
        "fouls_committed_and_won": agreement(fouls),
        "penalties_conceded_and_won": agreement(penalties),
    }


def _count(side: list[Row], *codes: int) -> int:
    return sum(total(row.events, codes) for row in side)


def _dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _screens(session: Session, club_id: int) -> dict[tuple[str, str], PlayerScreen]:
    """The latest entry per match and player."""
    current: dict[tuple[str, str], PlayerScreen] = {}
    for raw in session.scalars(
        select(ClubSnapshot.raw)
        .where(ClubSnapshot.club_id == club_id, ClubSnapshot.source_endpoint == "manual:in_game")
        .order_by(ClubSnapshot.observed_at, ClubSnapshot.id)
    ):
        observation = usable_observation(raw)
        for match_id, players in observation.screens.items() if observation else ():
            for player_id, screen in players.items():
                if screen is None:
                    current.pop((match_id, player_id), None)
                else:
                    current[match_id, player_id] = screen
    return current


def _screen_checks(
    matches: dict[str, Match], screens: dict[tuple[str, str], PlayerScreen]
) -> dict[str, Any]:
    rows = {
        (row.match_id, row.player_id): row
        for match_id in {match_id for match_id, _ in screens}
        if match_id in matches
        for side in _sides(matches[match_id]).values()
        for row in side
    }
    paired = [(rows[key], screen) for key, screen in screens.items() if key in rows]
    report: dict[str, Any] = {
        "players_compared": len(paired),
        "entries_without_a_played_row": len(screens) - len(paired),
        "statistics": {},
        "other_labels": {},
    }
    for statistic in CATALOGUE:
        listed = [
            (r, s.statistics[statistic.name]) for r, s in paired if statistic.name in s.statistics
        ]
        shown = [(row, value) for row, value in listed if value is not None]
        if not listed:
            continue
        entry: dict[str, Any] = {"status": statistic.status, "not_shown": len(listed) - len(shown)}
        for label, wanted in (("exploratory", False), ("fresh", True)):
            subset = [(r, v) for r, v in shown if (r.played_at >= statistic.declared) is wanted]
            if subset:
                entry[label] = _compare(statistic, subset)
        report["statistics"][statistic.name] = entry
    labels = sorted({label for _, screen in paired for label in screen.other})
    for label in labels:
        values = [(row, screen.other.get(label)) for row, screen in paired]
        shown = [(row, value) for row, value in values if isinstance(value, int)]
        report["other_labels"][label] = {
            "compared": len(shown),
            "nonzero": sum(value > 0 for _, value in shown),
            "fitting_codes": _fitting_codes(shown),
        }
    return report


def _compare(statistic, shown: list[tuple[Row, int]]) -> dict[str, Any]:
    def sources(row: Row) -> dict[str, int | None]:
        found = {}
        if statistic.named:
            found["named"] = row.named(statistic.named)
        if statistic.codes:
            found["events"] = total(row.events, statistic.codes) if row.events else None
        return found

    found = [(row, value, sources(row)) for row, value in shown]
    by_role: dict[str, dict[str, Any]] = {}
    for role in sorted({row.role for row, _ in shown}):
        rows = [(value, counts) for row, value, counts in found if row.role == role]
        by_role[role] = {
            source: agreement((counts[source], value) for value, counts in rows)
            for source in rows[0][1]
        }
    return {
        "matches": len({row.match_id for row, _ in shown}),
        "players": len({row.player_id for row, _ in shown}),
        "by_role": by_role,
        # Every single code that also fits. More than one means the screens cannot yet tell.
        "fitting_codes": _fitting_codes(shown),
        "disagreements": [
            {
                "ea_match_id": row.match_id,
                "ea_player_id": row.player_id,
                "role": row.role,
                "row": row.participation.statistics,
                "screen": value,
                **counts,
            }
            for row, value, counts in found
            if any(count != value for count in counts.values())
        ],
    }


def _fitting_codes(shown: list[tuple[Row, int]]) -> list[int]:
    if any(row.events is None for row, _ in shown) or not any(value for _, value in shown):
        return []
    codes = {code for row, _ in shown for code in row.events}
    return sorted(c for c in codes if all(row.events[c] == value for row, value in shown))


def write_screen_template(
    engine: Engine, club_id: int, path: Path, ea_match_id: str | None = None
) -> str:
    """Write a blank form for one match, by default the latest. It shows no EA counts, so that
    the screens are read without knowing the answer. Never overwrites a file."""
    with Session(engine) as session:
        matches = _matches(session, club_id)
        own = session.scalar(select(Club.ea_club_id).where(Club.id == club_id))
    if ea_match_id is None:
        ea_match_id = next(reversed(matches), None)
    if ea_match_id not in matches:
        raise LookupError("no such stored match; run a collection first")
    blank = {statistic.name: None for statistic in CATALOGUE}
    players = {
        row.player_id: {
            "player": row.raw.get("playername"),
            "position_played": None,
            "statistics": blank,
            "other": {},
        }
        for row in _sides(matches[ea_match_id]).get(own, [])
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as file:
        json.dump({"screens": {ea_match_id: players}}, file, indent=2, ensure_ascii=False)
    return ea_match_id
