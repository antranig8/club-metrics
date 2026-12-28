"""One collection cycle: fetch from EA, store what is new, and record what happened."""

import logging
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import Engine, Select, select, update
from sqlalchemy.exc import DataError, IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from app.config import Settings
from app.db.models import Club, ClubSnapshot, IngestionRun, PlayerStatSnapshot
from app.db.session import advisory_lock
from app.ea.client import (
    MATCH_TYPES,
    EABlockedError,
    EABudgetError,
    EAClient,
    EAError,
    EAInterruptedError,
    EARequestError,
    EASchemaError,
)
from app.ea.parsing import MatchParseError, ParsedMatch, parse_match, to_count, to_int
from app.ingestion import store

log = logging.getLogger(__name__)

# ClubSnapshot columns and the EA fields that fill them, shared by both progression endpoints.
_PROGRESSION_FIELDS = {
    "division_code": ("currentDivision", to_int),
    "leaderboard_points": ("points", to_int),
    "games_played": ("gamesPlayed", to_count),
    "wins": ("wins", to_count),
    "losses": ("losses", to_count),
    "ties": ("ties", to_count),
    "promotions": ("promotions", to_count),
    "relegations": ("relegations", to_count),
    "win_streak": ("wstreak", to_count),
    "unbeaten_streak": ("unbeatenstreak", to_count),
    "skill_rating": ("skillRating", to_int),
}

# Later readings say little about an opponent's strength on the day.
OPPONENT_WINDOW = timedelta(hours=24)
OPPONENTS_PER_CYCLE = 10

MAX_BACKOFF_SECONDS = 3600
# Schedulers can deliver one run twice. EA caches for this long, so a repeat gains nothing.
REPEAT_SECONDS = 300
# Allow extra idle time for a slow response before PostgreSQL ends a frozen session.
LEASE_MARGIN_SECONDS = 120


class SuspectResponseError(Exception):
    """A well-formed response that contradicts data already collected."""


@dataclass
class CycleResult:
    # running, success, partial, failed or interrupted, as recorded. Without a recorded run:
    # skipped (another run covers this one) or deferred (EA asked us to wait).
    status: str = "running"
    matches_synced: bool = False
    matches_inserted: int = 0
    matches_updated: int = 0
    matches_rejected: int = 0
    player_stats_inserted: int = 0
    snapshots_inserted: int = 0
    endpoint_results: dict[str, dict[str, Any]] = field(default_factory=dict)
    suspected_gaps: list[dict[str, Any]] = field(default_factory=list)
    # EA refused access or rate limited us; the worker slows down.
    blocked: bool = False
    retry_after: float | None = None
    out_of_time: bool = False


def next_delay(poll_interval: int, result: CycleResult | None, blocked_streak: int) -> float:
    """Normally the poll interval; doubled for each consecutive cycle in which EA blocked us."""
    delay = float(poll_interval)
    if blocked_streak:
        # Bound the exponent too: an indefinitely blocked worker must never overflow.
        cap = max(MAX_BACKOFF_SECONDS, poll_interval)
        delay = min(poll_interval * 2 ** min(blocked_streak, cap.bit_length()), cap)
    if result is not None and result.retry_after:
        delay = max(delay, result.retry_after)
    return delay


class Collector:
    def __init__(
        self,
        engine: Engine,
        client: EAClient,
        settings: Settings,
        *,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._engine = engine
        self._client = client
        self._settings = settings
        self._now = clock
        self._club_key = club_key(settings)

    def run(self, *, force_aggregates: bool = False, unattended: bool = False) -> CycleResult:
        """Run one cycle, unless another run covers it or EA asked us to wait."""
        budget = self._settings.cycle_budget_seconds
        lease = budget + LEASE_MARGIN_SECONDS
        with advisory_lock(self._engine, f"club-metrics:{self._club_key}", lease) as conn:
            if conn is None:
                log.warning("another worker is collecting this club; skipping this cycle")
                return CycleResult(status="skipped")
            # A late response cannot commit after PostgreSQL releases this session's lock.
            self._sessions = sessionmaker(conn, expire_on_commit=False)
            if reason := self._reason_to_wait(unattended):
                return CycleResult(status=reason)

            def check() -> None:
                # Check the owning session even on a retry without an intervening write.
                with conn.begin():
                    conn.exec_driver_sql("SELECT 1")
                if unattended and not self._settings.allows_unattended(self._now()):
                    raise EAInterruptedError("unattended authorization expired")

            def pause(seconds: float | None) -> None:
                with self._sessions.begin() as session:
                    run = session.get_one(IngestionRun, run_id)
                    run.retry_at = self._retry_at(
                        session, CycleResult(blocked=True, retry_after=seconds)
                    )

            self._client.start_budget(budget, check=check, pause=pause)
            run_id = self._start_run()
            result = CycleResult()
            try:
                self._collect(run_id, result, force_aggregates)
            except EAInterruptedError:
                result.status = "interrupted"
            except Exception as exc:
                if conn.invalidated:
                    # Reconnecting would let a superseded worker overwrite the new run.
                    raise
                result.status = "failed"
                result.matches_synced = False
                # The type only: database errors can quote row contents.
                self._finish_run(run_id, result, error=f"unexpected {type(exc).__name__}")
                raise
            self._finish_run(run_id, result)
            return result

    # --- Run bookkeeping -----------------------------------------------------------------

    def _recent_runs(self) -> Select[tuple[IngestionRun]]:
        return (
            select(IngestionRun)
            .where(IngestionRun.club_key == self._club_key)
            .order_by(IngestionRun.id.desc())
        )

    def _reason_to_wait(self, unattended: bool) -> str | None:
        """Read from the database, because a scheduled process remembers nothing."""
        with self._sessions() as session:
            last = session.scalars(self._recent_runs().limit(1)).first()
        if last is None:
            return None
        now = self._now()
        if last.retry_at is not None and now < last.retry_at:
            log.warning("EA refused an earlier cycle; waiting until %s", last.retry_at)
            return "deferred"
        completed = last.status in ("success", "partial", "failed")
        repeat = min(REPEAT_SECONDS, self._settings.poll_interval_seconds / 2)
        if unattended and completed and now - last.started_at < timedelta(seconds=repeat):
            log.info("the last cycle has only just run; skipping a repeated delivery")
            return "skipped"
        return None

    def _retry_at(self, session: Session, result: CycleResult) -> datetime | None:
        """Wait longer for each refusal in a row, including those of earlier processes."""
        if not result.blocked:
            return None
        streak = 1
        for earlier in session.scalars(self._recent_runs().offset(1).limit(32)):
            if earlier.retry_at is None:
                break
            streak += 1
        delay = next_delay(self._settings.poll_interval_seconds, result, streak)
        return self._now() + timedelta(seconds=delay)

    def _start_run(self) -> int:
        with self._sessions.begin() as session:
            # We hold the lock, so any run still marked as running died before finishing.
            session.execute(
                update(IngestionRun)
                .where(IngestionRun.club_key == self._club_key, IngestionRun.status == "running")
                .values(status="interrupted")
            )
            run = IngestionRun(club_key=self._club_key, started_at=self._now(), status="running")
            session.add(run)
            session.flush()
            return run.id

    def _finish_run(self, run_id: int, result: CycleResult, error: str | None = None) -> None:
        problems = [
            f"{endpoint}: {outcome['error']}"
            for endpoint, outcome in result.endpoint_results.items()
            if outcome.get("error")
        ]
        if error:
            problems.append(error)
        with self._sessions.begin() as session:
            run = session.get_one(IngestionRun, run_id)
            run.finished_at = self._now()
            run.status = result.status
            run.matches_synced = result.matches_synced
            run.matches_inserted = result.matches_inserted
            run.matches_updated = result.matches_updated
            run.matches_rejected = result.matches_rejected
            run.player_stats_inserted = result.player_stats_inserted
            run.snapshots_inserted = result.snapshots_inserted
            run.endpoint_results = result.endpoint_results
            run.error_summary = "; ".join(problems) or None
            if result.blocked or (
                not result.out_of_time and result.status in ("success", "partial")
            ):
                run.retry_at = self._retry_at(session, result)
        log.info(
            "run %s %s: %s new, %s updated, %s rejected matches; %s new snapshots; %s gaps",
            run_id,
            result.status,
            result.matches_inserted,
            result.matches_updated,
            result.matches_rejected,
            result.snapshots_inserted,
            len(result.suspected_gaps),
        )

    def _step(
        self, result: CycleResult, endpoint: str, action: Callable[[dict[str, Any]], None]
    ) -> None:
        """Run one endpoint so that its failure is recorded without affecting the others."""
        if result.blocked or result.out_of_time:
            why = "EA is blocking or rate limiting" if result.blocked else "the cycle ran too long"
            result.endpoint_results[endpoint] = {
                "status": "skipped",
                "error": f"not requested: {why}",
            }
            return
        outcome: dict[str, Any] = {"status": "ok"}
        result.endpoint_results[endpoint] = outcome
        try:
            action(outcome)
        except EAError as exc:
            outcome |= {"status": "error", "error": str(exc), "http_status": exc.status_code}
            outcome["attempts"] = exc.attempts
            if isinstance(exc, EAInterruptedError):
                raise
            if isinstance(exc, EABlockedError):
                result.blocked = True
                result.retry_after = exc.retry_after
            if isinstance(exc, EABudgetError):
                result.out_of_time = True
                # A wait that EA asked for still applies, even if we had no time to honor it.
                result.blocked = bool(exc.retry_after) or exc.status_code == 429
                result.retry_after = exc.retry_after
        except SuspectResponseError as exc:
            outcome |= {"status": "suspect", "error": str(exc)}
        except (DataError, IntegrityError) as exc:
            outcome |= {"status": "error", "error": f"could not store: {type(exc).__name__}"}
        if outcome["status"] != "ok":
            log.warning("%s: %s", endpoint, outcome.get("error"))

    # --- The cycle -----------------------------------------------------------------------

    def _collect(self, run_id: int, result: CycleResult, force_aggregates: bool) -> None:
        club = self._resolve_club(result, force_aggregates)
        if club is None:
            result.status = "failed"
            return
        with self._sessions.begin() as session:
            session.get_one(IngestionRun, run_id).club_id = club.id

        # Polled every cycle and stored on change, so the snapshots on either side of a match
        # are both on record even when EA updates its totals later than its match list.
        self._step(
            result,
            "clubs/overallStats",
            lambda outcome: self._progression(
                result,
                outcome,
                club,
                "clubs/overallStats",
                self._client.overall_stats(club.ea_club_id),
            ),
        )
        self._step(
            result,
            "currentSeasonLeaderboard/search",
            lambda outcome: self._progression(
                result,
                outcome,
                club,
                "currentSeasonLeaderboard/search",
                self._client.season_entry(club.ea_club_id, club.name),
            ),
        )

        self._retry_rejections(result, club)
        for match_type in MATCH_TYPES:
            self._step(
                result,
                f"clubs/matches:{match_type}",
                lambda outcome, match_type=match_type: self._matches(
                    run_id, result, outcome, club, match_type
                ),
            )

        self._collect_aggregates(result, club, force_aggregates)
        self._collect_opponents(result, club)

        outcomes = result.endpoint_results
        result.matches_synced = all(
            outcomes[f"clubs/matches:{match_type}"]["status"] == "ok" for match_type in MATCH_TYPES
        )
        statuses = {outcome["status"] for outcome in outcomes.values()}
        if statuses <= {"ok", "not_found"}:
            result.status = "success"
        else:
            result.status = "partial" if "ok" in statuses else "failed"

    def _resolve_club(self, result: CycleResult, force: bool) -> Club | None:
        """Verify the configured club with EA, at first and then at the aggregate interval."""
        settings = self._settings
        find = select(Club).filter_by(
            edition=settings.ea_game_edition,
            platform=settings.ea_platform,
            ea_club_id=settings.ea_club_id,
        )
        with self._sessions() as session:
            club = session.scalar(find)
        if club is not None and not force and not self._due(club.verified_at):
            return club

        def verify(outcome: dict[str, Any]) -> None:
            name = str(self._client.club_info(settings.ea_club_id)["name"])
            if settings.ea_club_name and name.casefold() != settings.ea_club_name.casefold():
                outcome["warning"] = "EA's club name differs from EA_CLUB_NAME"
                log.warning("EA's club name differs from EA_CLUB_NAME; check EA_CLUB_ID")
            with self._sessions.begin() as session:
                store.upsert_club(
                    session,
                    edition=settings.ea_game_edition,
                    platform=settings.ea_platform,
                    ea_club_id=settings.ea_club_id,
                    name=name,
                    now=self._now(),
                )

        self._step(result, "clubs/info", verify)
        with self._sessions() as session:
            return session.scalar(find)

    def _due(self, last: datetime | None) -> bool:
        interval = timedelta(seconds=self._settings.aggregate_interval_seconds)
        return last is None or self._now() - last >= interval

    def _progression(
        self,
        result: CycleResult,
        outcome: dict[str, Any],
        club: Club,
        endpoint: str,
        raw: dict[str, Any] | None,
    ) -> None:
        if raw is None:
            outcome |= {"status": "not_found", "error": "EA's search results omit this club"}
            return
        values = {
            column: convert(raw.get(key)) for column, (key, convert) in _PROGRESSION_FIELDS.items()
        }
        if all(value is None for value in values.values()):
            raise SuspectResponseError("no usable progression fields")
        self._snapshot(result, outcome, ClubSnapshot, club, endpoint, raw, values)

    def _snapshot(
        self,
        result: CycleResult,
        outcome: dict[str, Any],
        model: type[ClubSnapshot] | type[PlayerStatSnapshot],
        club: Club,
        endpoint: str,
        raw: Any,
        values: dict[str, Any] | None = None,
    ) -> None:
        with self._sessions.begin() as session:
            changed = store.store_snapshot(
                session,
                model,
                club_id=club.id,
                endpoint=endpoint,
                raw=raw,
                now=self._now(),
                values=values,
            )
        outcome["changed"] = changed
        result.snapshots_inserted += changed

    def _matches(
        self,
        run_id: int,
        result: CycleResult,
        outcome: dict[str, Any],
        club: Club,
        match_type: str,
    ) -> None:
        payloads = self._client.matches(club.ea_club_id, match_type)
        outcome["fetched"] = len(payloads)
        if not payloads:
            with self._sessions() as session:
                if store.has_matches(session, club.id, match_type):
                    raise SuspectResponseError("no matches returned, but some were before")
            return

        parsed: list[ParsedMatch] = []
        failures = 0
        for payload in payloads:
            try:
                parsed.append(parse_match(payload, club.ea_club_id))
            except MatchParseError as exc:
                failures += 1
                self._reject(result, club, match_type, payload, str(exc))

        with self._sessions.begin() as session:
            known, gap = store.inspect_window(session, club, match_type, parsed)
            outcome["known"] = len(known)  # A small overlap means matches were nearly lost.
            if gap:
                # Saved before the matches: once they are stored the gap is undetectable.
                result.suspected_gaps.append(gap)
                run = session.get_one(IngestionRun, run_id)
                run.suspected_gaps = list(result.suspected_gaps)
                log.warning("suspected gap in %s history: %s", match_type, gap)

        inserted: list[str] = []
        # Oldest first: if this is interrupted, the newest stored match still marks where to
        # resume, and anything missed shows up as a gap.
        for match in sorted(parsed, key=lambda match: match.played_at):
            if known.pop(match.ea_match_id, None) == match.content_hash:
                continue
            try:
                if self._store(result, club, match, match_type) == store.INSERTED:
                    inserted.append(match.ea_match_id)
            except MatchParseError as exc:
                failures += 1
                self._reject(result, club, match_type, match.raw, str(exc))
            except (DataError, IntegrityError) as exc:
                failures += 1
                self._reject(result, club, match_type, match.raw, f"database: {type(exc).__name__}")
        outcome["inserted_match_ids"] = inserted
        warnings = {m.ea_match_id: sorted(set(m.warnings)) for m in parsed if m.warnings}
        if warnings:
            outcome["warnings"] = warnings
        if failures:
            outcome |= {"status": "error", "error": f"{failures} match(es) could not be stored"}
        elif any(not m.participants_complete for m in parsed):
            raise SuspectResponseError("missing or unusable participant entries")

    def _store(
        self,
        result: CycleResult,
        club: Club,
        match: ParsedMatch,
        match_type: str,
        *,
        recovery: bool = False,
    ) -> str:
        """Store one match and its players atomically."""
        with self._sessions.begin() as session:
            stored, new_players = store.store_match(
                session, club, match, match_type, self._now(), recovery=recovery
            )
        result.player_stats_inserted += new_players
        result.matches_inserted += stored == store.INSERTED
        result.matches_updated += stored == store.UPDATED
        if stored != store.UNCHANGED:
            log.info("match %s %s", match.ea_match_id, stored)
            for warning in match.warnings:
                log.warning("match %s: %s", match.ea_match_id, warning)
        return stored

    def _reject(
        self, result: CycleResult, club: Club, match_type: str, raw: Any, error: str
    ) -> None:
        log.warning("%s: rejected a match: %s", match_type, error)
        try:
            with self._sessions.begin() as session:
                result.matches_rejected += store.reject_match(
                    session, club.id, match_type, raw, error, self._now()
                )
        except DataError:
            # PostgreSQL cannot hold this payload at all; it must not block newer matches.
            log.error("%s: a rejected match could not be saved", match_type)

    def _retry_rejections(self, result: CycleResult, club: Club) -> None:
        """Recover matches that an earlier version of the parser could not handle."""
        with self._sessions() as session:
            rejections = store.unresolved_rejections(session, club.id)
        for rejection in rejections:
            try:
                match = parse_match(rejection.raw, club.ea_club_id)
                self._store(result, club, match, rejection.api_match_type, recovery=True)
            except (MatchParseError, DataError, IntegrityError):
                continue
            with self._sessions.begin() as session:
                session.merge(rejection).resolved_at = self._now()

    def _collect_aggregates(self, result: CycleResult, club: Club, force: bool) -> None:
        def member_stats(outcome: dict[str, Any]) -> None:
            raw = self._client.member_stats(club.ea_club_id)
            self._snapshot(result, outcome, PlayerStatSnapshot, club, "members/stats", raw)
            names = {member["name"] for member in raw["members"]}
            with self._sessions.begin() as session:
                store.update_active_members(session, club.id, names)

        def career_stats(outcome: dict[str, Any]) -> None:
            raw = self._client.member_career_stats(club.ea_club_id)
            self._snapshot(result, outcome, PlayerStatSnapshot, club, "members/career/stats", raw)

        def playoffs(outcome: dict[str, Any]) -> None:
            raw = self._client.playoff_achievements(club.ea_club_id)
            self._snapshot(result, outcome, ClubSnapshot, club, "club/playoffAchievements", raw)

        for endpoint, model, action in (
            ("members/stats", PlayerStatSnapshot, member_stats),
            ("members/career/stats", PlayerStatSnapshot, career_stats),
            ("club/playoffAchievements", ClubSnapshot, playoffs),
        ):
            with self._sessions() as session:
                last = store.last_observed(session, model, club.id, endpoint)
            if force or self._due(last):
                self._step(result, endpoint, action)

    def _collect_opponents(self, result: CycleResult, club: Club) -> None:
        """Capture post-match context. It cannot establish strength before kickoff."""
        now = self._now()
        with self._sessions() as session:
            pending = store.opponents_to_observe(
                session, club.id, since=now - OPPONENT_WINDOW, until=now, limit=OPPONENTS_PER_CYCLE
            )
        if not pending:
            return

        def observe(outcome: dict[str, Any]) -> None:
            failed = 0
            observed = {}
            for club_match_id, opponent_id in pending:
                if opponent_id not in observed:
                    try:
                        raw = self._client.overall_stats(opponent_id)
                    except (EARequestError, EASchemaError):
                        raw = None
                    observed[opponent_id] = (raw, self._now())
                raw, seen_at = observed[opponent_id]
                if raw is None:
                    failed += 1
                    continue
                with self._sessions.begin() as session:
                    store.store_opponent(
                        session, club_match_id, raw, to_int(raw.get("skillRating")), seen_at
                    )
            outcome["fetched"] = len(pending) - failed
            if failed:
                outcome["warning"] = f"{failed} opponent(s) returned no usable totals"

        self._step(result, "clubs/overallStats:opponents", observe)


def club_key(settings: Settings) -> str:
    return f"{settings.ea_game_edition}/{settings.ea_platform}/{settings.ea_club_id}"


def record_baseline(engine: Engine, settings: Settings, raw: Any, now: datetime) -> bool:
    """Save the owner's in-game observation next to the API snapshots, as provided."""
    with Session(engine) as session, session.begin():
        club = session.scalar(
            select(Club).filter_by(
                edition=settings.ea_game_edition,
                platform=settings.ea_platform,
                ea_club_id=settings.ea_club_id,
            )
        )
        if club is None:
            raise LookupError("the club has not been collected yet; run a backfill first")
        return store.store_snapshot(
            session,
            ClubSnapshot,
            club_id=club.id,
            endpoint="manual:in_game",
            raw=raw,
            now=now,
        )
