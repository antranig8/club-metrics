"""Report what the stored matches can and cannot support yet. Read-only, private output.

Answers the Phase 3B questions that need no new captures (docs/phase-3b.md): how reliable one
appearance is, who loses evidence, how many outside players each role has, whether the likely
controller of AI teammates plays less with their own pro, what the possession codes may count,
how well opponents fix a role's reference, how far EA's two sources differ, and what is stored.
It names nobody, compares no players and changes no status.

    uv run --frozen python scripts/evidence_readiness.py > private/readiness.json

Matches from SEALED_FROM on are only counted. The checks frozen for them read them once, after
independent review of docs/phase-3b.md#archive-first:

    uv run --frozen python scripts/evidence_readiness.py --open-sealed > private/sealed-1.json
"""

import argparse
import hashlib
import json
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable
from datetime import UTC, datetime, timedelta
from itertools import pairwise
from math import ceil, fsum, sqrt
from pathlib import Path
from statistics import correlation, fmean, pstdev
from typing import Any

from app.config import Settings
from app.db.models import ClubSnapshot, Match
from app.db.session import make_engine
from app.ea import events, parsing
from app.ea.parsing import to_rating
from app.judging import classification, participation, statistics, validation
from app.judging.classification import category
from app.judging.evidence import configured_club
from app.judging.participation import measure
from app.judging.statistics import CATALOGUE, FINGERPRINT, VERIFIED, total
from app.judging.validation import COMPLETED, Row, _matches, _sides, _stored_checks, agreement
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
    "sealed": "matches kept unseen for the checks declared before anyone looked at them. Counted "
    "only. A session ends with a break of more than three hours.",
    "role_references": "opponents only, per full match. The spread is between full matches. The "
    "error is the standard error of the average in spreads, with each match as one cluster. "
    "Opponents of one club are no random sample, and the figures describe EA's records, not what "
    "people did.",
    "source_differences": "EA's named count minus its events, on both sides. The size is the root "
    "mean square in the role's spreads among opponents. Both sources can be wrong together, so it "
    "is no measure of the recording error, and a small value proves nothing.",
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
# The archive after the technical pilot. Nobody has looked at its values. Move this only in a
# reviewed PR that says which checks have used the matches it opens.
SEALED_FROM = datetime(2026, 12, 28, tzinfo=UTC)
SESSION_BREAK = timedelta(hours=3)
CORE = tuple(s for s in CATALOGUE if s.status == VERIFIED)
Observation = tuple[str, str, float]  # Person, match, value.
MISSING, INVALID = "missing", "invalid"


def tool_version() -> str:
    """Hash of the code that reads and selects rows, whatever the line endings."""
    used = (events, parsing, classification, participation, statistics, validation)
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


def sessions(times: Iterable[datetime]) -> int:
    ordered = sorted(times)
    breaks = sum(b - a > SESSION_BREAK for a, b in pairwise(ordered))
    return breaks + bool(ordered)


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
    return {"expected": expected, "spread": spread, "error": error / spread if spread else None}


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


def kind_of(row: Row) -> str | None:
    """Chosen by completed passes alone, so that no other count selects its own agreement."""
    named, events = (counted(row, COMPLETED, source) for source in ("named", "events"))
    if named is None or events is None:
        return None
    return "ordinary" if abs(named - events) <= COMPLETED.tolerance else "pass_surplus"


def source_differences(rows: list[Row], references: dict[str, Any]) -> dict[str, Any]:
    """How far EA's two counts of one thing differ, in the units the method's errors use."""
    found = {}
    for s in CORE:
        groups = defaultdict(list)
        for row in rows:
            known = references.get(row.role, {}).get("statistics", {}).get(s.name, {})
            spread = (known.get("events") or {}).get("spread")
            pair = [counted(row, s, source) for source in ("named", "events")]
            if spread and None not in pair and (kind := kind_of(row)):
                groups[kind].append((pair[0] - pair[1]) / spread)
        found[s.name] = {
            kind: {
                "rows": len(sizes),
                "differ": sum(x != 0 for x in sizes),
                "size": round(sqrt(fmean(x * x for x in sizes)), 2),
            }
            for kind, sizes in sorted(groups.items())
        }
    return found


def archive_checks(matches: list[Match]) -> dict[str, Any]:
    """The checks declared in docs/phase-3b.md#archive-first. Each could fail on the next match.

    They show nothing by person and nothing about the possession codes, which stay sealed.
    """
    everyone = {
        match.ea_match_id: [r for side in _sides(match, unrecorded=True).values() for r in side]
        for match in matches
    }
    ordinary = [row for rows in everyone.values() for row in rows if kind_of(row) == "ordinary"]
    stored = _stored_checks(matches)
    # A goal of someone whose record was lost belongs to nobody, as in the pilot.
    whole = [
        match
        for match in matches
        if all(r.participation.status == "played" for r in everyone[match.ea_match_id])
    ]
    surplus = stored["sides"]["inflated_rows_per_side"]
    checks = {}
    for s in CORE:
        if s.family != "passing":  # Passes chose the rows, so they cannot be tested on them.
            pairs = agreement((counted(r, s, "named"), counted(r, s, "events")) for r in ordinary)
            checks[f"{s.name}_agree"] = (pairs["exact"], pairs["nonzero"])
    for kind, expected in (("under_eleven", 1), ("eleven_people", 0)):
        sides = surplus.get(kind, {})
        checks[f"surplus_rows_{kind}"] = (sides.get(expected, 0), sum(sides.values()))
    score = _stored_checks(whole)["sides"]["score_explained"]
    known = score["exact"] + score["both_zero"]
    checks["score_rebuilt"] = (known, known + score["nonzero"] - score["exact"])
    for name in ("217 = 13+18", "157 = 36+37", "219 = 99+100+101+102+103"):
        found = stored["identities"][name]
        checks[name] = (found["held"], found["tested"])
    return {
        "matches": len(matches),
        "sessions": sessions(m.played_at for m in matches),
        "checks": {
            name: {
                "held": held,
                "tested": tested,
                "result": "untested" if not tested else "held" if held == tested else "refuted",
            }
            for name, (held, tested) in checks.items()
        },
    }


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


def report(engine: Engine, settings: Settings, *, open_sealed: bool = False) -> dict[str, Any]:
    club_id = configured_club(engine, settings)
    reading = engine.execution_options(isolation_level="REPEATABLE READ", postgresql_readonly=True)
    with Session(reading) as session:
        stored = [
            (category(match.api_match_type, match.raw).value or "unknown", match)
            for match in _matches(session, club_id).values()
        ]
        counter = session.scalars(
            select(ClubSnapshot)
            .where(
                ClubSnapshot.club_id == club_id,
                ClubSnapshot.source_endpoint == "currentSeasonLeaderboard/search",
            )
            .order_by(ClubSnapshot.observed_at.desc(), ClubSnapshot.id.desc())
            .limit(1)
        ).first()
    chosen = [match for kind, match in stored if kind in ("league", "playoff")]
    sealed = [match for match in chosen if match.played_at >= SEALED_FROM]
    opened = [match for match in chosen if match.played_at < SEALED_FROM]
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
        "matches_by_category": Counter(kind for kind, _ in stored),
        "season_counter_snapshot": snapshot,
        "sealed_from": SEALED_FROM,
        "statistics_catalogue": FINGERPRINT,
        "tool_version": tool_version(),
    }
    # Everything the figures depend on. Any change to it changes the fingerprint.
    inputs = [
        manifest,
        settings.ea_club_id,
        counter and counter.games_played,
        [(kind, m.ea_match_id, m.played_at, m.content_hash) for kind, m in stored],
    ]
    header = {
        "notice": NOTICE,
        "definitions": DEFINITIONS,
        "manifest": manifest,
        "input_fingerprint": hashlib.sha256(
            json.dumps(inputs, sort_keys=True, default=str).encode()
        ).hexdigest(),
        "sealed": {"matches": len(sealed), "sessions": sessions(m.played_at for m in sealed)},
    }
    if open_sealed:
        return header | {"archive_checks": {"sealed": archive_checks(sealed)}}
    return header | {
        "archive_checks": {"opened": archive_checks(opened)},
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
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--open-sealed", action="store_true", help="run the frozen checks on the sealed matches"
    )
    chosen = parser.parse_args()
    settings = Settings()
    engine = make_engine(settings.database_url.get_secret_value())
    found = report(engine, settings, open_sealed=chosen.open_sealed)
    print(json.dumps(found, indent=2, default=str))


if __name__ == "__main__":
    main()
