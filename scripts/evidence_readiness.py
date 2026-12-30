"""Report what the stored matches can and cannot support yet. Read-only, private output.

Answers the Phase 3B questions that need no new captures (docs/phase-3b.md): how reliable one
appearance is, who loses evidence, how many outside players each role has, whether the likely
controller of AI teammates plays less with their own pro, what the possession codes may count,
how well opponents fix a role's reference, how far EA's two sources differ, and what is stored.
It names nobody, compares no players and changes no status.

    uv run --frozen python scripts/evidence_readiness.py --cohort private/cohort-local.json \
        > private/readiness.json

It loads only the matches that the private record of scripts/archive_seal.py lists as opened, and
stops unless they are exactly the admitted ones.
Sealed and unlisted ones are counted from their category and time (docs/phase-3b.md#the-seal).
"""

import argparse
import hashlib
import json
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable
from math import ceil, fsum, sqrt
from pathlib import Path
from statistics import correlation, fmean, pstdev
from typing import Any

import archive_seal
from app.config import Settings
from app.db.models import ClubSnapshot, Match
from app.db.session import make_engine
from app.ea import events, parsing
from app.ea.parsing import to_rating
from app.judging import classification, participation, statistics, validation
from app.judging.evidence import configured_club
from app.judging.participation import measure
from app.judging.statistics import CATALOGUE, FINGERPRINT, VERIFIED, total
from app.judging.validation import Row, _sides
from archive_seal import COMPETITIVE, Person
from sqlalchemy import Engine, select
from sqlalchemy.orm import Session

NOTICE = (
    "Private and exploratory. Reliability is the share of variance between people, from one-way "
    "variance components on role-standardized outfield values. It includes lasting attribution "
    "errors, so a high value is no proof of skill. Few people and matches make it imprecise."
)
DEFINITIONS = {
    "readable": "our outfield appearances with a usable value",
    "exact": "readable values on which both EA sources agree. Null if there is only one source.",
    "missing, invalid": "our outfield appearances in the cohort without a usable value",
    "rows, people": "used in the estimate. People with one readable value are left out.",
    "reconciled_rows_only": "both sources within the diagnostic tolerance, not always exact",
    "fixed_norms": "lowest and highest estimate without one person or match, role norms kept",
    "own_pro_opportunity": "completed passes per second in events, of the one club player per "
    "match whose named count is furthest above their events, against others in the same role. "
    "That player is the likely controller of AI teammates, which is unconfirmed. Few events raise "
    "the surplus and lower the rate, so this choice alone can produce a ratio below 1. Only "
    "a separate record of who was on ANY can test the question.",
    "possession_codes": "correlations of community codes. They can refute a label, not prove one.",
    "refitted_norms": "the same, with role norms measured again. Neither is a confidence interval.",
    "sealed, unlisted": "matches kept unseen for the checks declared before anyone looked at them, "
    "and matches the private record does not list. Counted only. A session ends with a break of "
    "more than three hours.",
    "role_references": "opponents only, per full match and weighted by playing time. The spread is "
    "between rates, which are volatile for part of a match. The error is the standard error of the "
    "average in spreads, with each match as one cluster, for the matches that contribute. "
    "Opponents of one club are no random sample, and the figures describe EA's records, not what "
    "people did.",
    "source_differences": "EA's named count minus its events, on both sides, grouped by completed "
    "passes. The scaled size is the unweighted root mean square of these count gaps, divided by "
    "the role's spread of event rates among opponents. It measures disagreement between the "
    "sources, not the error of either. Both can be wrong together.",
}
SELECTION = (
    "Every opened league and playoff match of the configured club. Everyone "
    "with positive playing time on either side, including technical pilots for research only. "
    "Count zero-time club rows separately. Reliability excludes withheld rows and goalkeepers."
)
# People seen once who fix a role average as well as 30 people seen ten times, if one
# appearance has a reliability of 0.2. A planning input, not a requirement.
PLANNED_PEOPLE = 107
# Community labels under test (docs/phase-3b.md). None is established.
LOST, WON, FAILED_PASS = (105, 106, 107), (108, 109, 110), (216,)
CORE = tuple(s for s in CATALOGUE if s.status == VERIFIED)
Observation = tuple[str, str, float]  # Person, match, value.
MISSING, INVALID = "missing", "invalid"


def tool_version() -> str:
    """Hash of the code that reads and selects rows, whatever the line endings."""
    used = (archive_seal, events, parsing, classification, participation, statistics, validation)
    paths = [Path(__file__), *(Path(module.__file__) for module in used)]
    text = "\0".join(path.read_text(encoding="utf-8") for path in paths)
    return hashlib.sha256(text.encode()).hexdigest()


def repeated(values: Iterable[Observation]) -> list[Observation]:
    """Only distinct matches can provide another observation of a person."""
    unique = {}
    for observation in values:
        key = observation[:2]
        if unique.setdefault(key, observation) != observation:
            raise ValueError("conflicting values for one appearance")
    seen = Counter(person for person, _ in unique)
    return [v for v in unique.values() if seen[v[0]] > 1]


def reliability(values: Iterable[Observation]) -> float | None:
    """Between-person share of variance, from people seen more than once."""
    people = defaultdict(list)
    for person, _, value in repeated(values):
        people[person].append(value)
    groups = list(people.values())
    n, k = sum(map(len, groups)), len(groups)
    if k < 3:
        return None
    centre = sum(map(sum, groups)) / n
    within = sum((x - fmean(v)) ** 2 for v in groups for x in v) / (n - k)
    between = sum(len(v) * (fmean(v) - centre) ** 2 for v in groups) / (k - 1)
    size = (n - sum(len(v) ** 2 for v in groups) / n) / (k - 1)
    signal = max(0.0, (between - within) / size)
    return signal / (signal + within) if signal + within else None


Reader = Callable[[Row], float | str]  # A value, or why there is none.


def standardized(rows: list[Row], read: Reader, own: str) -> list[Observation]:
    """Our players' values, against everyone who played that role in these matches."""
    roles = defaultdict(list)
    for row in rows:
        if not isinstance(x := read(row), str):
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


def left_out(rows: list[Row], read: Reader, own: str, key: int) -> dict[str, list[float] | None]:
    """Range of estimates when one person or one match is removed, before or after the norms."""
    values = standardized(rows, read, own)
    fixed, refitted = [], []
    for unit in {v[key] for v in values}:
        fixed.append(reliability(v for v in values if v[key] != unit))
        others = [r for r in rows if (r.player_id, r.match_id)[key] != unit]
        refitted.append(reliability(standardized(others, read, own)))

    def span(found: list[float | None]) -> list[float] | None:
        kept = [f for f in found if f is not None]
        return [round(min(kept), 2), round(max(kept), 2)] if kept else None

    return {"fixed_norms": span(fixed), "refitted_norms": span(refitted)}


def readers() -> dict[str, Reader]:
    def field(key: str, parse: Callable[[Any], Any]) -> Reader:
        def read(row: Row) -> float | str:
            if row.raw.get(key) is None:
                return MISSING
            value = parse(row.raw[key])
            return INVALID if value is None else float(value)

        return read

    found = {"ea_rating": field("rating", to_rating)}
    for s in CATALOGUE:
        if s.status in (VERIFIED, "named_only"):
            found[s.name] = field(s.named, parsing.to_count)
        elif s.name == "interceptions":
            found[s.name] = lambda row, codes=s.codes: (
                INVALID
                if row.events is None
                else float(total(row.events, codes))
                if row.events
                else MISSING
            )
    return found


def estimate(name: str, read: Reader, rows: list[Row], own: str) -> dict[str, Any]:
    ours = [(row, read(row)) for row in rows if row.club_id == own]
    readable = [row for row, value in ours if not isinstance(value, str)]
    compared = any(s.name == name and s.status == VERIFIED for s in CATALOGUE)
    values = standardized(rows, read, own)
    used = repeated(values)
    found = reliability(values)
    return {
        "readable_rows": len(readable),
        "readable_people": len({row.player_id for row in readable}),
        "exact_rows": sum(
            measure(row.raw, row.participation)[name]["value"] is not None for row in readable
        )
        if compared
        else None,
        MISSING: sum(value == MISSING for _, value in ours),
        INVALID: sum(value == INVALID for _, value in ours),
        "rows": len(used),
        "people": len({person for person, _, _ in used}),
        "estimate": None if found is None else round(found, 2),
        "without_one_person": left_out(rows, read, own, 0),
        "without_one_match": left_out(rows, read, own, 1),
    }


def own_pro_opportunity(rows: list[Row], own: str) -> dict[str, Any]:
    """Whether the likely controller of AI teammates does less with their own pro."""
    matches, pairs, left_out = defaultdict(list), [], Counter()
    completed = next(s for s in CATALOGUE if s.name == "passes_completed")
    for row in rows:
        named, seconds = row.named(completed.named), row.named("secondsPlayed")
        if row.club_id == own and row.events and seconds and named is not None:
            counted = total(row.events, completed.codes)
            matches[row.match_id].append((named - counted, counted / seconds, row.role))
    for people in matches.values():
        surplus = max(extra for extra, *_ in people)
        likely = [(rate, role) for extra, rate, role in people if extra == surplus]
        if surplus <= completed.tolerance:
            left_out["nobody_with_a_surplus"] += 1
        elif len(likely) > 1:  # Picking one of them would choose the answer.
            left_out["tied_surplus"] += 1
        else:
            ((rate, role),) = likely
            others = [r for extra, r, theirs in people if theirs == role and extra < surplus]
            if others:
                pairs.append((rate, fmean(others)))
            else:
                left_out["nobody_else_in_the_role"] += 1

    def ratio(chosen: list[tuple[float, float]]) -> float | None:
        """Of sums, so that a match without a pass still counts."""
        theirs = sum(other for _, other in chosen)
        return sum(rate for rate, _ in chosen) / theirs if theirs else None

    found = {
        "matches": len(pairs),
        "without_a_pass": sum(rate == 0 for rate, _ in pairs),
        "left_out": dict(left_out),
        "ratio": None,
        "without_one_match": None,
    }
    without = [ratio(pairs[:i] + pairs[i + 1 :]) for i in range(len(pairs))]
    if len(pairs) < 3 or None in without:
        return found
    spread = [round(min(without), 2), round(max(without), 2)]
    return found | {"ratio": round(ratio(pairs), 2), "without_one_match": spread}


def possession_codes(rows: list[Row]) -> dict[str, Any]:
    """One side's losses should rise with the other's regains, and include its failed passes."""
    counted = [r for r in rows if r.events]
    sides = defaultdict(lambda: defaultdict(Counter))
    for row in counted:
        sides[row.match_id][row.club_id].update(row.events)
    pairs = {
        "lost_by_a_side_and_won_by_the_other": [
            (total(a, LOST), total(b, WON))
            for clubs in sides.values()
            if len(clubs) == 2
            for a, b in (tuple(clubs.values()), tuple(clubs.values())[::-1])
        ],
        "lost_and_failed_passes_by_a_player": [
            (total(r.events, LOST), total(r.events, FAILED_PASS)) for r in counted
        ],
    }
    return {
        name: {
            "pairs": len(found),
            "correlation": round(correlation(*zip(*found, strict=True)), 2)
            if len(found) > 2 and all(len(set(side)) > 1 for side in zip(*found, strict=True))
            else None,
        }
        for name, found in pairs.items()
    }


def counted(row: Row, statistic: statistics.Statistic, source: str) -> int | None:
    """One source's count. A withheld row has zeros in every named field, which are no counts."""
    if source == "events":
        return total(row.events, statistic.codes) if row.events and statistic.codes else None
    if not statistic.named or row.participation.statistics == "withheld":
        return None
    return row.named(statistic.named)


def reference(values: list[tuple[str, float, float]]) -> dict[str, Any] | None:
    """Production per full match from (match, share of the match, count), and how well it is known.

    People of one match share it, so the match is the unit and not the person.
    """
    clusters = {match for match, *_ in values}
    if len(clusters) < 3:
        return None
    time = fsum(share for _, share, _ in values)
    expected = fsum(count for *_, count in values) / time
    spread = sqrt(fsum(s * (count / s - expected) ** 2 for _, s, count in values) / time)
    missed = defaultdict(float)
    for match, share, count in values:
        missed[match] += count - expected * share
    n = len(clusters)
    error = sqrt(n / (n - 1) * fsum(x * x for x in missed.values())) / time
    return {
        "matches": n,
        "expected": expected,
        "spread": spread,
        "error": error / spread if spread else None,
    }


def role_references(rows: list[Row], own: str) -> dict[str, Any]:
    """What opponents say about each role, for the reference error of the candidate method."""
    outside = defaultdict(list)
    for row in rows:
        if row.club_id != own and row.participation.clock_share:
            outside[row.role].append(row)
    found = {}
    for role, theirs in sorted(outside.items()):
        found[role] = {
            "matches": len({r.match_id for r in theirs}),
            "people": len({r.player_id for r in theirs}),
            "statistics": {},
        }
        for s in CATALOGUE:
            if s.status in ("experimental", "contradictory"):
                continue
            for source in ("named", "events"):
                values = [
                    (r.match_id, r.participation.clock_share, count)
                    for r in theirs
                    if (count := counted(r, s, source)) is not None
                ]
                if values:
                    found[role]["statistics"].setdefault(s.name, {})[source] = reference(values)
    return found


def source_differences(rows: list[Row], references: dict[str, Any]) -> dict[str, Any]:
    """How often EA's two counts of one thing differ, and how far where a spread is known.

    Rows are grouped as in the frozen checks, by the sign of the difference in completed passes.
    """
    found = {}
    for s in CORE:
        groups = defaultdict(list)
        for row in rows:
            known = references.get(row.role, {}).get("statistics", {}).get(s.name, {})
            spread = (known.get("events") or {}).get("spread")
            events = total(row.events, s.codes) if row.events is not None else None
            groups[Person(row.raw).kind].append((row.named(s.named), events, spread))
        found[s.name] = {}
        for kind, values in sorted(groups.items()):
            gaps = [(a - b, spread) for a, b, spread in values if None not in (a, b)]
            scaled = [gap / spread for gap, spread in gaps if spread]
            found[s.name][kind] = {
                "rows": len(gaps),
                "unreadable": len(values) - len(gaps),
                "differ": sum(gap != 0 for gap, _ in gaps),
                "scaled_rows": len(scaled),
                "scaled_size": round(sqrt(fmean(x * x for x in scaled)), 2) if scaled else None,
            }
    return found


def readiness(rows: list[Row], own: str, matches: int) -> dict[str, Any]:
    # Resolve identity before fitting norms or counting outside players. The caller
    # selects a single edition/platform and the current revision of each match.
    unique = {}
    for row in rows:
        key = (row.match_id, row.player_id)
        if unique.setdefault(key, row) != row:
            raise ValueError("conflicting rows for one appearance")
    unrecorded = Counter(
        r.role
        for r in unique.values()
        if r.club_id == own and r.participation.status == "unrecorded"
    )
    rows = [r for r in unique.values() if r.participation.status == "played"]
    outfield = [
        row
        for row in rows
        if row.participation.statistics != "withheld" and row.role not in ("goalkeeper", "unknown")
    ]
    cohorts = {
        "all_readable_rows": outfield,
        "reconciled_rows_only": [
            row for row in outfield if row.participation.statistics == "reconciled"
        ],
    }
    ours = [row for row in rows if row.club_id == own]
    people = defaultdict(Counter)
    for row in ours:
        people[row.player_id][row.participation.statistics] += 1
    outside = defaultdict(Counter)
    for row in rows:
        if row.club_id != own:
            outside[row.role][row.player_id] += 1
    references = role_references(rows, own)
    return {
        "matches": matches,
        "our_rows_by_role": Counter(row.role for row in ours),
        "reliability": {
            name: {cohort: estimate(name, read, chosen, own) for cohort, chosen in cohorts.items()}
            for name, read in readers().items()
        },
        "lost_evidence": {
            "unrecorded_by_role": unrecorded,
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
        "own_pro_opportunity": own_pro_opportunity(rows, own),
        "possession_codes": possession_codes(rows),
        "role_references": references,
        "source_differences": source_differences(rows, references),
        "outside_players": {
            role: {
                "people": len(seen),
                "seen_more_than_once": sum(count > 1 for count in seen.values()),
                "matches_for_planned_people": ceil(PLANNED_PEOPLE * matches / len(seen)),
            }
            for role, seen in sorted(outside.items())
        },
    }


def report(engine: Engine, settings: Settings, record: Path) -> dict[str, Any]:
    cohort = archive_seal.load_cohort(record.read_bytes(), settings)
    club_id = configured_club(engine, settings)
    with Session(archive_seal.read_only(engine)) as session:
        stored = archive_seal.metadata(session, club_id)
        archive_seal.verify(stored, cohort.opened, None, archive_seal.SEALED_FROM)
        opened = session.scalars(
            select(Match)
            .where(archive_seal.admitted(settings, cohort.opened))
            .order_by(Match.played_at, Match.id)
        ).all()
        counter = session.execute(
            select(
                ClubSnapshot.id,
                ClubSnapshot.observed_at,
                ClubSnapshot.last_observed_at,
                ClubSnapshot.games_played,
            )
            .where(
                ClubSnapshot.club_id == club_id,
                ClubSnapshot.source_endpoint == "currentSeasonLeaderboard/search",
            )
            .order_by(ClubSnapshot.observed_at.desc(), ClubSnapshot.id.desc())
            .limit(1)
        ).first()
    chosen = [match for match in stored if match.category in COMPETITIVE]
    sealed = [match for match in chosen if match.ea_match_id in cohort.sealed]
    listed = cohort.opened.keys() | cohort.sealed.keys()
    rows = [
        row for match in opened for side in _sides(match, unrecorded=True).values() for row in side
    ]
    snapshot = counter and {
        "id": counter.id,
        "observed_at": counter.observed_at,
        "last_observed_at": counter.last_observed_at,
    }
    manifest = {
        # The local row number. EA's club ID enters the fingerprint but is not printed.
        "club": club_id,
        "edition": settings.ea_game_edition,
        "platform": settings.ea_platform,
        "selection": SELECTION,
        "matches_by_category": Counter(match.category for match in stored),
        "season_counter_snapshot": snapshot,
        "sealed_from": cohort.sealed_from,
        "sealed_until": cohort.sealed_until,
        "statistics_catalogue": FINGERPRINT,
        "tool_version": tool_version(),
    }
    # Everything the figures depend on. Any change to it changes the fingerprint. A revision of a
    # match that was not read must not show, so those enter by category and time alone.
    inputs = [
        manifest,
        settings.ea_club_id,
        counter and counter.games_played,
        sorted(cohort.opened.items()),
        [(m.category, m.played_at) for m in stored],
    ]
    return {
        "notice": NOTICE,
        "definitions": DEFINITIONS,
        "manifest": manifest,
        "input_fingerprint": hashlib.sha256(
            json.dumps(inputs, sort_keys=True, default=str).encode()
        ).hexdigest(),
        "sealed": {
            "matches": len(sealed),
            "sessions": max(archive_seal.sessions(m.played_at for m in sealed), default=0),
        },
        "unlisted": sum(match.ea_match_id not in listed for match in chosen),
        "archive_checks": {"opened": archive_seal.archive_checks(opened)},
        **readiness(rows, settings.ea_club_id, len(opened)),
        "continuity": {
            "all_history": {
                "first_stored": min((m.played_at for m in chosen), default=None),
                "last_stored": max((m.played_at for m in chosen), default=None),
                "matches": Counter(m.api_match_type for m in chosen),
            },
            "season_games_reported": counter.games_played if counter else None,
            "limit": "EA's counter covers its current season, whose start is not verified. "
            "Comparing it with all stored history cannot show how complete a window is.",
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0], allow_abbrev=False)
    parser.add_argument(
        "--cohort", type=Path, required=True, help="private record made by archive_seal.py"
    )
    chosen = parser.parse_args()
    settings = Settings()
    engine = make_engine(settings.database_url.get_secret_value())
    try:
        found = report(engine, settings, chosen.cohort)
    except archive_seal.SealError as exc:
        raise SystemExit(f"stopped: {exc}") from None
    print(json.dumps(found, indent=2, default=str))


if __name__ == "__main__":
    main()
