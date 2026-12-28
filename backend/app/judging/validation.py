"""Test the statistics catalogue against stored matches and the owner's in-game screens.

The report counts agreement and lists every failure. It never changes a status. Matches played
before a statistic was declared are exploratory; later ones test it. Exact pairs where both
sides are zero are counted apart, because they say nothing about what a code means.
"""

import hashlib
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
from app.judging.classification import category
from app.judging.observations import Observation, usable_observation
from app.judging.participation import Participation, assess, human_players, match_clock
from app.judging.statistics import CATALOGUE, DECLARED, FINGERPRINT, total

COMPLETED = next(s for s in CATALOGUE if s.name == "passes_completed")
NOTICE = (
    "Private. Fresh is a timing filter only. Match sides and repeated players are dependent. "
    "Fitting codes are exploratory. Agreement cannot establish individual attribution. "
    "Score reconstructions are diagnostics. Unknown or omitted participants limit coverage."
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


def _cohort(match: Match, declared: datetime) -> str:
    # Friendlies may be scripted. Do not pool them with competitive checks.
    kind = category(match.api_match_type, match.raw).value
    if kind not in ("league", "playoff"):
        return kind or "unknown_category"
    if match.played_at < declared or match.first_seen_at < declared:
        return "exploratory"
    return "fresh"


def validation_report(engine: Engine, club_id: int) -> dict[str, Any]:
    with Session(engine.execution_options(isolation_level="REPEATABLE READ")) as session:
        matches = _matches(session, club_id)
        own = session.scalar(select(Club.ea_club_id).where(Club.id == club_id))
        screens, rejected, history = resolve_screens(session, club_id, matches, own)
    # Combined checks must not treat a later mapping change as predeclared.
    cutoff = max(DECLARED, *(s.declared for s in CATALOGUE))
    cohorts = defaultdict(list, exploratory=[], fresh=[])
    for match in matches.values():
        cohorts[_cohort(match, cutoff)].append(match)
    inputs = [
        club_id,
        own,
        FINGERPRINT,
        IDENTITIES,
        cutoff,
        [
            (m.ea_match_id, m.api_match_type, m.played_at, m.first_seen_at, m.content_hash)
            for m in matches.values()
        ],
        history,
    ]
    return {
        "notice": NOTICE,
        "statistics_catalogue": FINGERPRINT,
        "declared": cutoff,
        "input_fingerprint": hashlib.sha256(
            json.dumps(inputs, sort_keys=True, default=str).encode()
        ).hexdigest(),
        "stored": {label: _stored_checks(group) for label, group in cohorts.items()},
        "screens": _screen_checks(matches, screens, rejected),
    }


def _matches(session: Session, club_id: int, ids: set[str] | None = None) -> dict[str, Match]:
    query = (
        select(Match)
        .join(ClubMatch, ClubMatch.match_id == Match.id)
        .where(ClubMatch.club_id == club_id)
        .order_by(Match.played_at, Match.id)
    )
    if ids is not None:
        query = query.where(Match.ea_match_id.in_(ids))
    return {match.ea_match_id: match for match in session.scalars(query)}


def _sides(match: Match, *, unrecorded: bool = False) -> dict[str, list[Row]]:
    """Everyone with playing time, on both sides, by club. Optionally also rows with none."""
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
            status = row.participation.status
            if status == "played" or (unrecorded and status == "unrecorded"):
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
                pair = (row.named(statistic.named), counted)
                grouped["all"].append(pair)
                grouped[row.participation.statistics].append(pair)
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
        if not row.events:
            continue
        a, b = total(row.events, left), total(row.events, right)
        if a or (relation == "=" and b):
            tested += 1
            held += a == b if relation == "=" else a <= b
    return {"held": held, "tested": tested}


def _side_checks(sides: list[tuple[Match, dict[str, list[Row]]]]) -> dict[str, Any]:
    """Compare three competing score reconstructions. None allocates personal credit."""
    inflated: dict[str, Counter[int]] = defaultdict(Counter)
    score, named, events, assists, fouls, penalties = [], [], [], [], [], []
    for match, clubs in sides:
        teams = _dict(match.raw.get("clubs"))
        complete = {
            cid
            for cid, squad in clubs.items()
            if human_players(match.raw, cid) == len(squad) and all(r.events for r in squad)
        }
        for club_id, team in teams.items():
            side = clubs.get(club_id, [])
            states = Counter(row.participation.statistics for row in side)
            people = human_players(match.raw, club_id)
            goals = to_count(_dict(team).get("goals"))
            totals = [row.named("goals") for row in side]
            named.append(
                (
                    goals,
                    sum(totals) if side and people == len(side) and None not in totals else None,
                )
            )
            if club_id not in complete:
                score.append((goals, None))
                events.append((goals, None))
                continue
            events.append((goals, _count(side, 214)))
            # Select on passes alone, without seeing whether the goal counts agree.
            deltas = [
                row.named("passesmade") - _count([row], *COMPLETED.codes)
                for row in side
                if row.named("passesmade") is not None
            ]
            if len(deltas) == len(side):
                kind = (
                    "someone_withheld"
                    if states["withheld"]
                    else "eleven_people"
                    if people == 11
                    else "under_eleven"
                    if people < 11
                    else "over_eleven"
                )
                inflated[kind][states["inflated"]] += 1
                hybrid = [
                    row.named("goals") if delta > COMPLETED.tolerance else row.events[214]
                    for row, delta in zip(side, deltas, strict=True)
                ]
                score.append((goals, None if None in hybrid else sum(hybrid)))
            else:
                score.append((goals, None))
            assists.append(_count(side, 115) <= _count(side, 11))
            if len(teams) == 2 and complete == teams.keys():
                other = next(team for club, team in clubs.items() if club != club_id)
                fouls.append((_count(side, 2, 3), _count(other, 4)))
                penalties.append((_count(side, 94), _count(other, 203)))
    return {
        "inflated_rows_per_side": dict(sorted(inflated.items())),
        "unclassified_sides": len(score) - sum(sum(c.values()) for c in inflated.values()),
        "score_from_events": agreement(events),
        "score_from_named": agreement(named),
        "score_explained": agreement(score),
        "second_assists_within_assists": {"held": sum(assists), "tested": len(assists)},
        "fouls_committed_and_won": agreement(fouls),
        "penalties_conceded_and_won": agreement(penalties),
    }


def _count(side: list[Row], *codes: int) -> int:
    return sum(total(row.events, codes) for row in side)


def _dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def resolve_screens(session: Session, club_id: int, matches: dict[str, Match], own: str):
    """Resolve corrections by our own roster only. Retain provenance for the current pairs."""
    current = {}
    rejected = {}
    history = []
    rosters = {}
    for snapshot in session.scalars(
        select(ClubSnapshot)
        .where(ClubSnapshot.club_id == club_id, ClubSnapshot.source_endpoint == "manual:in_game")
        .order_by(ClubSnapshot.observed_at, ClubSnapshot.id)
    ):
        observation = usable_observation(snapshot.raw)
        if not observation or not observation.screens:
            continue
        history.append([snapshot.id, snapshot.observed_at, snapshot.raw])
        for match_id, players in observation.screens.items():
            match = matches.get(match_id)
            if match and match_id not in rosters:
                side = _sides(match, unrecorded=True).get(own, [])
                rosters[match_id] = {r.player_id: r for r in side}
            for player_id, screen in players.items():
                key = (match_id, player_id)
                if screen is None:
                    current.pop(key, None)
                    rejected.pop(key, None)
                    continue
                row = rosters.get(match_id, {}).get(player_id)
                if not row or snapshot.observed_at < row.played_at:
                    rejected[key] = "no_own_row_at_import"
                    continue
                if screen.player and screen.player != row.raw.get("playername"):
                    rejected[key] = "player_name_mismatch"
                    continue
                if key in current and not screen.has_data():
                    continue
                rejected.pop(key, None)
                current[key] = (row, screen, snapshot.id)
    return current, rejected, history


def _screen_checks(matches, current, rejected) -> dict[str, Any]:
    paired = [(row, screen) for row, screen, _ in current.values()]
    report: dict[str, Any] = {
        "players_compared": sum(screen.has_data() for _, screen in paired),
        "entries_without_a_row": len(rejected),
        "unmatched": [
            {"ea_match_id": mid, "ea_player_id": pid, "reason": reason}
            for (mid, pid), reason in rejected.items()
        ],
        "sources": [
            {
                "ea_match_id": row.match_id,
                "ea_player_id": row.player_id,
                "snapshot_id": sid,
                "match_hash": matches[row.match_id].content_hash,
                "ea_role": row.role,
                "position_played": screen.position_played,
                "row": row.participation.statistics,
            }
            for row, screen, sid in current.values()
        ],
        "statistics": {},
        "other_labels": {},
    }
    for statistic in CATALOGUE:
        listed = [
            (r, s.statistics[statistic.name], s.position_played or "unknown")
            for r, s in paired
            if statistic.name in s.statistics
        ]
        shown = [(row, value, role) for row, value, role in listed if value is not None]
        if not listed:
            continue
        entry: dict[str, Any] = {"status": statistic.status, "not_shown": len(listed) - len(shown)}
        groups = defaultdict(list)
        for row, value, role in shown:
            groups[_cohort(matches[row.match_id], statistic.declared)].append((row, value, role))
        for label, subset in groups.items():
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


def _compare(statistic, shown: list[tuple[Row, int, str]]) -> dict[str, Any]:
    def sources(row: Row) -> dict[str, int | None]:
        found = {}
        if statistic.named:
            found["named"] = row.named(statistic.named)
        if statistic.codes:
            found["events"] = total(row.events, statistic.codes) if row.events else None
        return found

    found = [(row, value, role, sources(row)) for row, value, role in shown]
    keys = found[0][3].keys()

    def by_role(observed: bool):
        groups = defaultdict(list)
        for row, value, role, counts in found:
            groups[role if observed else row.role].append((value, counts))
        return {
            role: {source: agreement((c[source], v) for v, c in pairs) for source in keys}
            for role, pairs in sorted(groups.items())
        }

    support = {}
    for source in keys:
        informative = [r for r, v, _, c in found if c[source] is not None and (v or c[source])]
        support[source] = {
            "matches": len({r.match_id for r in informative}),
            "players": len({r.player_id for r in informative}),
        }
    return {
        "matches": len({row.match_id for row, _, _ in shown}),
        "players": len({row.player_id for row, _, _ in shown}),
        "by_role": by_role(False),
        "by_observed_role": by_role(True),
        "support": support,
        "fitting_codes": _fitting_codes([(r, v) for r, v, _ in shown]),
        "disagreements": [
            {
                "ea_match_id": row.match_id,
                "ea_player_id": row.player_id,
                "role": row.role,
                "position_played": role,
                "row": row.participation.statistics,
                "screen": value,
                **counts,
            }
            for row, value, role, counts in found
            if any(count is not None and count != value for count in counts.values())
        ],
    }


def _fitting_codes(shown: list[tuple[Row, int]]) -> list[int]:
    if any(not row.events for row, _ in shown) or not any(value for _, value in shown):
        return []
    codes = {code for row, _ in shown for code in row.events}
    return sorted(c for c in codes if all(row.events[c] == value for row, value in shown))


def check_screen_rosters(
    engine: Engine, club_id: int, observation: Observation, now: datetime
) -> None:
    """Reject mismatched imports before they can supersede a good observation."""
    with Session(engine) as session:
        matches = _matches(session, club_id, set(observation.screens))
        own = session.scalar(select(Club.ea_club_id).where(Club.id == club_id))
    for mid, players in observation.screens.items():
        match = matches.get(mid)
        if not match or match.played_at > now:
            raise ValueError(f"no played match for this club: {mid}")
        side = _sides(match, unrecorded=True).get(own, [])
        roster = {r.player_id: r.raw.get("playername") for r in side}
        for pid, screen in players.items():
            if screen is None:
                continue  # Allow withdrawal after a roster correction.
            if pid not in roster or (screen.player and roster[pid] != screen.player):
                raise ValueError(f"screen does not match the club roster: {mid}/{pid}")


def write_screen_template(
    engine: Engine,
    club_id: int,
    path: Path,
    ea_match_id: str | None = None,
    statistics: list[str] | None = None,
) -> str:
    """Write a blank form for one match, by default the latest. It shows no EA counts, so that
    the screens are read without knowing the answer. Never overwrites a file."""
    with Session(engine) as session:
        if ea_match_id is None:
            ea_match_id = session.scalar(
                select(Match.ea_match_id)
                .join(ClubMatch)
                .where(ClubMatch.club_id == club_id)
                .order_by(Match.played_at.desc(), Match.id.desc())
                .limit(1)
            )
        matches = _matches(session, club_id, {ea_match_id} if ea_match_id else set())
        own = session.scalar(select(Club.ea_club_id).where(Club.id == club_id))
    if ea_match_id not in matches:
        raise LookupError("no such stored match; run a collection first")
    known = {s.name for s in CATALOGUE}
    if statistics and set(statistics) - known:
        raise ValueError("unknown statistic in template selection")
    blank = {s.name: None for s in CATALOGUE if not statistics or s.name in statistics}
    players = {
        row.player_id: {
            "player": row.raw.get("playername"),
            "position_played": None,
            "statistics": blank,
            "other": {},
        }
        for row in _sides(matches[ea_match_id], unrecorded=True).get(own, [])
    }
    if not players:
        raise LookupError("no readable rows for this club in this match")
    form = {
        "match_played_at": matches[ea_match_id].played_at.isoformat(),
        "recording_reference": None,
        "notes": None,
        "screens": {ea_match_id: players},
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as file:
        json.dump(form, file, indent=2, ensure_ascii=False)
    return ea_match_id
