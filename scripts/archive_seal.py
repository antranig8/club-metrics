"""Keep unseen matches unseen, and run the checks frozen for them once.

The plan, the definitions and who must approve what are in docs/phase-3b.md#archive-first.
A private record lists every match by its EA ID and revision, as opened or sealed. Payloads are only
ever requested for listed matches, and a record counts only if its opened matches are the ones
ADMITTED fixes. So no correction, new match or new record can move an unseen match into an analysis.
Messages carry counts, dates and digests, never an ID.

    python scripts/archive_seal.py record --out private/cohort-local.json
    python scripts/archive_seal.py reconcile private/cohort-*.json --out private/cohort.json

`open` needs independent review and the owner's approval of that one run:

    python scripts/archive_seal.py open --cohort private/cohort.json \
        --commit SHA --record-sha256 DIGEST --operator NAME --approval "who approved what, and when"
"""

import argparse
import hashlib
import json
import subprocess
from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from functools import cached_property
from itertools import pairwise
from pathlib import Path
from typing import Annotated, Any, NamedTuple

from app.config import Settings
from app.db.models import ClubMatch, Match
from app.db.session import make_engine
from app.ea.parsing import to_count
from app.judging.classification import category
from app.judging.evidence import configured_club
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import Engine, literal_column, select, text, tuple_
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Session

# Declared 2026-12-28, amended 2026-12-29 before any opening. The end is exclusive, and later
# matches belong to later hypotheses.
SEALED_FROM = datetime(2026, 12, 28, tzinfo=UTC)
SEALED_UNTIL = datetime(2026, 12, 29, 5, tzinfo=UTC)
# Sealed matches as (session, UTC date, matches).
DECLARED = ((1, "2026-12-28", 7), (2, "2026-12-29", 9))
# Digest of the 11 matches admitted before the seal, by EA ID and revision. From a backup whose last
# match was stored on 2026-12-27, before the first sealed one was played. Change it only in a
# reviewed PR that says which checks have used the matches it adds.
ADMITTED = "7e40cb3d0b5a3ca5cdd88b38796c4951d6d311ce8743aedc4ffe2232df43640f"
SESSION_BREAK = timedelta(hours=3)
COMPETITIVE = ("league", "playoff")


class SealError(RuntimeError):
    """The archive is not the one that was declared. Nothing sealed was read."""


# The nine frozen checks. They see completed passes, the fields below and nothing else.

TOLERANCE = 2  # Declared. EA's two counts of completed passes may differ by this much.
COMPLETED = (215, 153)
PERSONAL = {"goals": (214,), "shots": (217, 218), "assists": (11,)}
IDENTITIES = {
    "217 = 13+18": ((217,), (13, 18)),
    "157 = 36+37": ((157,), (36, 37)),
    "219 = 99+100+101+102+103": ((219,), (99, 100, 101, 102, 103)),
}
ALLOWED = {
    str(code): code
    for codes in (COMPLETED, *PERSONAL.values(), *(c for pair in IDENTITIES.values() for c in pair))
    for code in codes
}


@dataclass(frozen=True)
class Person:
    """The part of one row that the checks may see."""

    raw: Mapping[str, Any]

    def named(self, key: str) -> int | None:
        return to_count(self.raw.get(key))

    @cached_property
    def _events(self) -> dict[int, int | None] | None:
        """Allowed codes only. Any other is skipped before its value is even looked at."""
        found: dict[int, int | None] = {}
        for bucket in range(4):
            content = self.raw.get(f"match_event_aggregate_{bucket}")
            if not isinstance(content, str):
                return None
            for item in content.split(","):
                name, _, value = item.partition(":")
                if (code := ALLOWED.get(name.strip())) is not None:
                    count, before = to_count(value), found.get(code, 0)
                    found[code] = None if None in (count, before) else before + count
        return found

    def events(self, codes: Iterable[int]) -> int | None:
        if self._events is None:
            return None
        counts = [self._events.get(code, 0) for code in codes]
        return None if None in counts else sum(counts)

    @cached_property
    def time(self) -> str:
        seconds = self.named("secondsPlayed")
        return "unknown_time" if seconds is None else "timed" if seconds else "zero_time"

    @cached_property
    def kind(self) -> str:
        """From completed passes alone, so that no tested count can choose its own row."""
        named, events = self.named("passesmade"), self.events(COMPLETED)
        if named is None or events is None:
            return "unreadable"
        if not named:
            # Empty although EA recorded passes, or no pass at all to tell if they are empty.
            return "blank" if events else "no_passes"
        surplus = named - events
        if abs(surplus) <= TOLERANCE:
            return "ordinary"
        return "surplus" if surplus > 0 else "deficit"


@dataclass
class Tally:
    """What one check rests on. Two zeros agree about nothing, so they are no support."""

    held: int = 0
    tested: int = 0
    both_zero: int = 0
    unreadable: int = 0
    excluded: Counter[str] = field(default_factory=Counter)
    sessions: set[int] = field(default_factory=set)

    def add(self, session: int, held: bool) -> None:
        self.tested += 1
        self.held += held
        self.sessions.add(session)

    def compare(self, session: int, left: int | None, right: int | None) -> None:
        if left is None or right is None:
            self.unreadable += 1
        elif left == right == 0:
            self.both_zero += 1
        else:
            self.add(session, left == right)

    def result(self) -> dict[str, Any]:
        verdict = "refuted" if self.held < self.tested else "held" if self.tested else "untested"
        return {
            **{name: getattr(self, name) for name in ("held", "tested", "both_zero", "unreadable")},
            "excluded": dict(sorted(self.excluded.items())),
            "informative_sessions": len(self.sessions),
            "result": verdict,
        }


def sessions(times: Iterable[datetime]) -> list[int]:
    """The session of each time, in order of time. A long break starts a new one."""
    ordered = sorted(times)
    found = [1] if ordered else []
    for before, after in pairwise(ordered):
        found.append(found[-1] + (after - before > SESSION_BREAK))
    return found


def archive_checks(matches: Iterable[Any]) -> dict[str, Any]:
    """Anything with `played_at` and a `raw` that holds players and clubs. Totals only."""
    matches = sorted(matches, key=lambda match: match.played_at)
    numbers = sessions(match.played_at for match in matches)
    agree = {f"{name}_agree": Tally() for name in PERSONAL}
    short, full, score = Tally(), Tally(), Tally()
    identities = {name: Tally() for name in IDENTITIES}
    for match, session in zip(matches, numbers, strict=True):
        clubs, squads = _dict(match.raw.get("clubs")), _dict(match.raw.get("players"))
        sides = {club: [Person(_dict(p)) for p in _dict(squads.get(club)).values()]
                 for club in clubs.keys() | squads.keys()}  # fmt: skip
        everyone = [person for side in sides.values() for person in side]
        for person in everyone:
            for name, codes in PERSONAL.items():
                tally = agree[f"{name}_agree"]
                if person.time != "timed" or person.kind != "ordinary":
                    why = person.time if person.time != "timed" else person.kind
                    tally.excluded[why] += 1
                else:
                    tally.compare(session, person.named(name), person.events(codes))
            for name, (left, right) in IDENTITIES.items():
                if person.time != "timed":
                    identities[name].excluded[person.time] += 1
                else:
                    identities[name].compare(session, person.events(left), person.events(right))
        # A goal of someone whose record was lost belongs to nobody, as in the pilot. An unknown
        # time may be such a record, so it leaves out both sides of the match too.
        lost = _first(everyone, "zero_time", "unknown_time")
        for club, side in sides.items():
            timed = sum(person.time == "timed" for person in side)
            tally, expected = (short, 1) if timed < 11 else (full, 0)
            why = _first(side, "zero_time", "unknown_time", "unreadable", "blank")
            if not side or why or timed > 11:
                tally.excluded["no_rows" if not side else why or "over_eleven"] += 1
            else:
                tally.add(session, sum(p.kind == "surplus" for p in side) == expected)
            if lost or not side:
                score.excluded[lost or "no_rows"] += 1
            else:
                goals = [_goals(person) for person in side]
                rebuilt = None if None in goals else sum(goals)
                score.compare(session, to_count(_dict(clubs.get(club)).get("goals")), rebuilt)
    checks = {
        **agree,
        "one_surplus_on_a_short_side": short,
        "no_surplus_on_a_full_side": full,
        "score_rebuilt": score,
        **identities,
    }
    return {
        "matches": len(matches),
        "sessions": max(numbers, default=0),
        "checks": {name: tally.result() for name, tally in checks.items()},
    }


def _dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _first(people: list[Person], *states: str) -> str | None:
    found = {state for person in people for state in (person.time, person.kind)}
    return next((state for state in states if state in found), None)


def _goals(person: Person) -> int | None:
    if person.kind == "unreadable":
        return None  # Which source to use is unknown.
    return person.named("goals") if person.kind == "surplus" else person.events(PERSONAL["goals"])


# Which matches may be read.

Digest = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]


class Cohort(BaseModel):
    """Private. EA match IDs and the revision of each, never a value from a match."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    edition: str
    platform: str
    ea_club_id: str
    sealed_from: AwareDatetime
    sealed_until: AwareDatetime
    opened: dict[str, Digest]
    sealed: dict[str, Digest]

    @model_validator(mode="after")
    def _check(self) -> "Cohort":
        if (self.sealed_from, self.sealed_until) != (SEALED_FROM, SEALED_UNTIL):
            raise ValueError("the record was made for another declaration")
        if self.opened.keys() & self.sealed.keys():
            raise ValueError("a match cannot be both opened and sealed")
        return self


class Stored(NamedTuple):
    """All that may be known of any stored match."""

    ea_match_id: str
    api_match_type: str
    played_at: datetime
    content_hash: str
    category: str


class Payload(NamedTuple):
    played_at: datetime
    raw: dict[str, Any]


def read_only(engine: Engine) -> Engine:
    return engine.execution_options(isolation_level="REPEATABLE READ", postgresql_readonly=True)


# One entry for each club, holding only EA's category code. A club that is no object, or whose code
# is missing or no scalar, keeps its place, so that the classifier sees how many sides there are.
CODES = literal_column(
    """(select jsonb_agg(case
        when jsonb_typeof(side.value) <> 'object' then null
        when jsonb_typeof(side.value -> 'matchType') in ('string', 'number')
            then jsonb_build_object('matchType', side.value -> 'matchType')
        else '{}' end)
    from jsonb_each(case when jsonb_typeof(matches.raw -> 'clubs') = 'object'
        then matches.raw -> 'clubs' else '{}' end) as side)""",
    JSONB,
).label("codes")


def metadata(session: Session, club_id: int) -> list[Stored]:
    """Category, time and revision. PostgreSQL picks EA's category codes out of the payload."""
    query = (
        select(Match.ea_match_id, Match.api_match_type, Match.played_at, Match.content_hash, CODES)
        .join(ClubMatch, ClubMatch.match_id == Match.id)
        .where(ClubMatch.club_id == club_id)
        .order_by(Match.played_at, Match.id)
    )
    return [
        Stored(
            *(ea_match_id, kind, played_at, content_hash),
            category(kind, {"clubs": dict(enumerate(clubs or ()))}).value or "unknown",
        )
        for ea_match_id, kind, played_at, content_hash, clubs in session.execute(query)
    ]


def verify(
    stored: Iterable[Stored], listed: Mapping[str, str], start: datetime | None, end: datetime
) -> None:
    """Every listed match is here, unchanged, competitive and where it was declared."""
    found = {match.ea_match_id: match for match in stored}
    problems = Counter()
    for key, revision in listed.items():
        if (match := found.get(key)) is None:
            problems["missing"] += 1
        elif match.content_hash != revision:
            problems["revised"] += 1
        elif match.category not in COMPETITIVE:
            problems["not competitive"] += 1
        elif not (start is None or start <= match.played_at) or match.played_at >= end:
            problems["moved in time"] += 1
    if problems:
        raise SealError(f"listed matches differ from the archive: {dict(problems)}")


def admitted(settings: Settings, listed: Mapping[str, str]) -> Any:
    """The only condition under which a payload is requested: a listed key at a listed revision."""
    return (
        (Match.edition == settings.ea_game_edition)
        & (Match.platform == settings.ea_platform)
        & tuple_(Match.ea_match_id, Match.content_hash).in_(list(listed.items()))
    )


def digest(listed: Mapping[str, str]) -> str:
    return hashlib.sha256(json.dumps(sorted(listed.items())).encode()).hexdigest()


def by_session(times: Iterable[datetime]) -> tuple[tuple[int, str, int], ...]:
    """Matches by session and UTC date. A session across midnight keeps its number on both."""
    times = sorted(time.astimezone(UTC) for time in times)
    found = Counter(zip(sessions(times), (str(time.date()) for time in times), strict=True))
    return tuple((*key, count) for key, count in sorted(found.items()))


def load_cohort(record: bytes, settings: Settings) -> Cohort:
    """A record of any store is only a proposal until it names exactly the admitted matches."""
    cohort = Cohort.model_validate_json(record)
    if (cohort.edition, cohort.platform, cohort.ea_club_id) != (
        settings.ea_game_edition,
        settings.ea_platform,
        settings.ea_club_id,
    ):
        raise SealError("the record belongs to another club, edition or platform")
    if digest(cohort.opened) != ADMITTED:
        raise SealError("the record does not open exactly the matches admitted before the seal")
    return cohort


def record(engine: Engine, settings: Settings, path: Path) -> dict[str, Any]:
    """List what one store holds now, as a proposal. Matches after the declared end are left out."""
    club_id = configured_club(engine, settings)
    with Session(read_only(engine)) as session:
        stored = [m for m in metadata(session, club_id) if m.category in COMPETITIVE]
    opened = [m for m in stored if m.played_at < SEALED_FROM]
    sealed = [m for m in stored if SEALED_FROM <= m.played_at < SEALED_UNTIL]
    cohort = Cohort(
        edition=settings.ea_game_edition,
        platform=settings.ea_platform,
        ea_club_id=settings.ea_club_id,
        sealed_from=SEALED_FROM,
        sealed_until=SEALED_UNTIL,
        opened={m.ea_match_id: m.content_hash for m in opened},
        sealed={m.ea_match_id: m.content_hash for m in sealed},
    )
    _write(path, cohort.model_dump(mode="json"))
    return {
        "opened": len(opened),
        "opened_as_admitted": digest(cohort.opened) == ADMITTED,
        "sealed": by_session(m.played_at for m in sealed),
        "left_out": len(stored) - len(opened) - len(sealed),
    }


def reconcile(paths: Iterable[Path], out: Path) -> dict[str, Any]:
    """One record from the records of several stores. Copies of a match must be identical."""
    records = [Cohort.model_validate_json(path.read_text(encoding="utf-8")) for path in paths]
    groups: dict[str, dict[str, str]] = {"opened": {}, "sealed": {}}
    scope = ("edition", "platform", "ea_club_id")
    if not records or len({tuple(getattr(r, s) for s in scope) for r in records}) != 1:
        raise SealError("the records do not describe one club")
    for cohort in records:
        for name, known in groups.items():
            for key, revision in getattr(cohort, name).items():
                if known.setdefault(key, revision) != revision:
                    raise SealError("two stores hold different revisions of one match")
    if groups["opened"].keys() & groups["sealed"].keys():
        raise SealError("a match is opened in one store and sealed in another")
    if digest(groups["opened"]) != ADMITTED:
        raise SealError("the records do not open exactly the matches admitted before the seal")
    written = _write(out, records[0].model_copy(update=groups).model_dump(mode="json"))
    counts = {name: len(known) for name, known in groups.items()}
    return counts | {"record_sha256": written}


def can_write(session: Session) -> bool:
    return session.scalar(
        text("select has_table_privilege('matches', 'INSERT, UPDATE, DELETE, TRUNCATE')")
    )


def open_once(
    engine: Engine,
    settings: Settings,
    path: Path,
    *,
    commit: str,
    record_sha256: str,
    operator: str,
    approval: str,
) -> Path:
    """One attempt for each record. Whatever happens after the first payload is asked for counts."""
    if not (operator.strip() and approval.strip()):
        raise SealError("name the operator and the owner's approval")
    attempt, result = path.with_suffix(".attempt.json"), path.with_suffix(".result.json")
    if attempt.exists() or result.exists():
        raise SealError("this record was already used; stop for review")
    if reviewed_code() != commit:
        raise SealError("the code is not the reviewed commit, or has uncommitted changes")
    approved = path.read_bytes()  # Once. A file changed after this has no effect.
    if hashlib.sha256(approved).hexdigest() != record_sha256:
        raise SealError("this is not the record that was approved")
    cohort = load_cohort(approved, settings)
    club_id = configured_club(engine, settings)
    with Session(read_only(engine)) as session:
        if can_write(session):
            raise SealError("use a login that can only read")
        stored = metadata(session, club_id)
        verify(stored, cohort.opened, None, SEALED_FROM)
        verify(stored, cohort.sealed, SEALED_FROM, SEALED_UNTIL)
        listed = cohort.opened.keys() | cohort.sealed.keys()
        if any(
            m.ea_match_id not in listed and m.played_at < SEALED_UNTIL and m.category != "friendly"
            for m in stored
        ):
            raise SealError("the archive holds a match of this period that the record lacks")
        found = by_session(m.played_at for m in stored if m.ea_match_id in cohort.sealed)
        if found != DECLARED:
            raise SealError(f"declared {DECLARED}, found {found}")
        log = {
            "status": "started",
            "started_at": datetime.now(UTC).isoformat(),
            "commit": commit,
            "record_sha256": record_sha256,
            "opened": len(cohort.opened),
            "sealed": found,
            "operator": operator,
            "approval": approval,
        }
        _write(attempt, log)
        try:
            rows = session.execute(
                select(Match.played_at, Match.raw["players"], Match.raw["clubs"]).where(
                    admitted(settings, cohort.sealed)
                )
            ).all()
            if len(rows) != len(cohort.sealed):
                raise SealError("not every sealed match could be read")
            checks = archive_checks(
                Payload(time, {"players": players, "clubs": clubs}) for time, players, clubs in rows
            )
            result_sha256 = _write(result, checks)
        except BaseException as exc:
            # The type only. A message could quote a value.
            _replace(attempt, log | {"status": "interrupted", "error": type(exc).__name__})
            raise
    _replace(
        attempt,
        log
        | {
            "status": "finished",
            "finished_at": datetime.now(UTC).isoformat(),
            "result_sha256": result_sha256,
        },
    )
    return result


def reviewed_code() -> str | None:
    """The commit of this checkout, or None if a tracked file differs from it."""

    def git(*command: str) -> str:
        return subprocess.run(
            ["git", *command],
            cwd=Path(__file__).parent,
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip()

    return (
        None if git("status", "--porcelain", "--untracked-files=no") else git("rev-parse", "HEAD")
    )


def _write(path: Path, content: Any) -> str:
    """Never over an existing file. Returns the digest of what was written."""
    data = json.dumps(content, indent=2).encode()
    with path.open("xb") as file:
        file.write(data)
    return hashlib.sha256(data).hexdigest()


def _replace(path: Path, content: Any) -> None:
    path.write_text(json.dumps(content, indent=2), encoding="utf-8", newline="\n")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0], allow_abbrev=False)
    commands = parser.add_subparsers(dest="command", required=True)
    make = commands.add_parser("record", allow_abbrev=False)
    make.add_argument("--out", type=Path, required=True)
    merge = commands.add_parser("reconcile", allow_abbrev=False)
    merge.add_argument("records", type=Path, nargs="+")
    merge.add_argument("--out", type=Path, required=True)
    run = commands.add_parser("open", allow_abbrev=False)
    run.add_argument("--cohort", type=Path, required=True)
    details = ("commit", "record_sha256", "operator", "approval")
    for name in details:
        run.add_argument(f"--{name.replace('_', '-')}", required=True)
    chosen = parser.parse_args()
    try:
        if chosen.command == "reconcile":
            print(json.dumps(reconcile(chosen.records, chosen.out)))
            return
        settings = Settings()
        engine = make_engine(settings.database_url.get_secret_value())
        if chosen.command == "record":
            print(json.dumps(record(engine, settings, chosen.out)))
            return
        given = {name: getattr(chosen, name) for name in details}
        print("written:", open_once(engine, settings, chosen.cohort, **given))
    except SealError as exc:
        raise SystemExit(f"stopped: {exc}") from None


if __name__ == "__main__":
    main()
