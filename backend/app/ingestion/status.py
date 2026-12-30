"""Freshness, continuity and what needs attention."""

from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import Connection, Engine, func, select
from sqlalchemy.orm import Session

from app.config import Settings
from app.db.models import (
    Club,
    ClubMatch,
    ClubSnapshot,
    IngestionRun,
    Match,
    MatchClassification,
    MatchRevision,
    PlayerStatSnapshot,
    RejectedMatch,
)
from app.ea.client import MATCH_TYPES, MAX_MATCHES
from app.ingestion.continuity import interruptions, league_shortfalls
from app.judging.classification import RULE_VERSION, compare_classifications

STALE_AFTER_INTERVALS = 3
# A scheduled run may start 15 minutes late and take a few more. Beyond this one was missed, and
# EA's window can run out before the next.
LATEST_FINISH = timedelta(minutes=25)
RECENT = timedelta(days=30)
# Lost matches stay lost. Raise each loss for a while, then leave it to the report.
NEW_LOSS = timedelta(days=7)
# With this many of ten matches known already, a slightly later run would have lost some.
LOW_OVERLAP = 3
NEW_LOW_OVERLAP = timedelta(days=1)
REPEATED_REFUSALS = 3
# Classification follows collection. New evidence may wait this long after the cycle's own limit.
CLASSIFIED_WITHIN = timedelta(minutes=5)
ENDING_SOON = timedelta(days=2)


def overdue_after(poll_interval_seconds: int) -> timedelta:
    """How old the last sync may be. Long intervals tolerate no missed run."""
    interval = timedelta(seconds=poll_interval_seconds)
    return min(interval * STALE_AFTER_INTERVALS, interval + LATEST_FINISH)


def collection_status(
    engine: Engine | Connection, settings: Settings, now: datetime
) -> dict[str, Any]:
    with Session(engine) as session:
        runs = select(IngestionRun).where(IngestionRun.club_key == settings.club_key)
        newest_first = runs.order_by(IngestionRun.id.desc())
        last_run = session.scalars(newest_first.limit(1)).first()
        synced = select(
            func.min(IngestionRun.finished_at), func.max(IngestionRun.finished_at)
        ).where(IngestionRun.club_key == settings.club_key, IngestionRun.matches_synced)
        first_sync, last_sync = session.execute(synced).one()
        gap_runs = session.scalars(
            newest_first.where(func.jsonb_array_length(IngestionRun.suspected_gaps) > 0).limit(20)
        ).all()

        latest_refusals = session.scalars(newest_first.limit(REPEATED_REFUSALS)).all()

        max_age = overdue_after(settings.poll_interval_seconds)
        report: dict[str, Any] = {
            "healthy": last_sync is not None and now - last_sync <= max_age,
            "last_successful_sync": last_sync,
            "first_successful_sync": first_sync,
            "last_run": last_run
            and {
                "started_at": last_run.started_at,
                "finished_at": last_run.finished_at,
                "status": last_run.status,
                "errors": last_run.error_summary,
                "matches_with_warnings": sum(
                    len(outcome.get("warnings", {}))
                    for outcome in last_run.endpoint_results.values()
                ),
            },
            "suspected_gaps": [
                {"detected_at": run.started_at, **gap}
                for run in gap_runs
                for gap in run.suspected_gaps
            ],
        }

        club_id = session.scalar(
            select(Club.id).filter_by(
                edition=settings.ea_game_edition,
                platform=settings.ea_platform,
                ea_club_id=settings.ea_club_id,
            )
        )
        by_type = session.execute(
            select(
                Match.api_match_type,
                func.count(),
                func.min(Match.played_at),
                func.max(Match.played_at),
            )
            .join(ClubMatch, ClubMatch.match_id == Match.id)
            .where(ClubMatch.club_id == club_id)
            .group_by(Match.api_match_type)
        )
        report["matches"] = {
            match_type: {"count": count, "earliest": earliest, "latest": latest}
            for match_type, count, earliest, latest in by_type
        }
        report["snapshots_last_confirmed"] = {
            endpoint: last
            for model in (ClubSnapshot, PlayerStatSnapshot)
            for endpoint, last in session.execute(
                select(model.source_endpoint, func.max(model.last_observed_at))
                .where(model.club_id == club_id)
                .group_by(model.source_endpoint)
            )
        }
        report["unresolved_rejected_matches"] = session.scalar(
            select(func.count()).where(
                RejectedMatch.club_id == club_id, RejectedMatch.resolved_at.is_(None)
            )
        )
        grace = timedelta(seconds=settings.cycle_budget_seconds) + CLASSIFIED_WITHIN
        report["matches_awaiting_classification"] = _awaiting(session, club_id, now - grace)
        report["repeatedly_refused"] = len(latest_refusals) == REPEATED_REFUSALS and all(
            run.retry_at for run in latest_refusals
        )
        report["waiting_until"] = last_run and last_run.retry_at
        report["unattended_until"] = settings.unattended_until
        report |= _continuity(session, settings, club_id, now, max_age)
        report["attention"] = _attention(report, settings, now)
        return report


def _awaiting(session: Session, club_id: int | None, settled: datetime) -> int:
    """Matches whose conclusions are missing or no longer follow from the stored evidence.

    Evidence newer than `settled` may still be on its way through classification. Until it is
    older, only matches count that were stored before and never classified under these rules.
    """
    if club_id is None:
        return 0
    waiting = {match_id for match_id, _ in compare_classifications(session, club_id)[1]}
    if not waiting:
        return 0
    of_club = ClubMatch.club_id == club_id
    changes = (
        select(func.max(Match.first_seen_at)).join(ClubMatch).where(of_club),
        select(func.max(MatchRevision.replaced_at))
        .join(ClubMatch, ClubMatch.match_id == MatchRevision.match_id)
        .where(of_club),
        select(func.max(ClubSnapshot.observed_at)).where(ClubSnapshot.club_id == club_id),
        select(
            func.max(func.greatest(RejectedMatch.first_seen_at, RejectedMatch.resolved_at))
        ).where(RejectedMatch.club_id == club_id),
    )
    if all(at is None or at < settled for at in map(session.scalar, changes)):
        return len(waiting)
    never_classified = session.scalars(
        select(ClubMatch.id)
        .join(Match, Match.id == ClubMatch.match_id)
        .where(
            of_club,
            Match.first_seen_at < settled,
            ~select(MatchClassification.id)
            .where(
                MatchClassification.club_match_id == ClubMatch.id,
                MatchClassification.rule_version == RULE_VERSION,
            )
            .exists(),
        )
    )
    return len(waiting.intersection(never_classified))


def _continuity(
    session: Session, settings: Settings, club_id: int | None, now: datetime, max_age: timedelta
) -> dict[str, Any]:
    recent = (
        IngestionRun.club_key == settings.club_key,
        IngestionRun.matches_synced,
        IngestionRun.finished_at >= now - RECENT,
    )
    synced_at = session.scalars(
        select(IngestionRun.finished_at).where(*recent).order_by(IngestionRun.finished_at)
    ).all()

    def smallest_overlaps(since: datetime) -> dict[str, int | None]:
        found = {}
        for match_type in MATCH_TYPES:
            outcome = IngestionRun.endpoint_results[f"clubs/matches:{match_type}"]
            found[match_type] = session.scalar(
                select(func.min(outcome["known"].as_integer())).where(
                    *recent,
                    IngestionRun.finished_at >= since,
                    outcome["fetched"].as_integer() == MAX_MATCHES,
                    # Exclude the initial import, but count a disjoint later window.
                    (outcome["known"].as_integer() > 0)
                    | IngestionRun.suspected_gaps.contains([{"match_type": match_type}]),
                )
            )
        return found

    league = session.scalars(
        select(Match.played_at)
        .join(ClubMatch, ClubMatch.match_id == Match.id)
        .where(ClubMatch.club_id == club_id, Match.api_match_type == "leagueMatch")
        .order_by(Match.played_at)
    ).all()
    readings = session.execute(
        select(ClubSnapshot.observed_at, ClubSnapshot.last_observed_at, ClubSnapshot.games_played)
        .where(
            ClubSnapshot.club_id == club_id,
            ClubSnapshot.source_endpoint == "currentSeasonLeaderboard/search",
            ClubSnapshot.games_played.is_not(None),
        )
        .order_by(ClubSnapshot.observed_at, ClubSnapshot.id)
    ).all()
    return {
        "interruptions_last_30_days": [
            {"from": start, "to": end} for start, end in interruptions(synced_at, now, max_age)
        ],
        # Of ten matches returned, how few were already stored. At zero, matches may be lost.
        "smallest_window_overlap_last_30_days": smallest_overlaps(now - RECENT),
        "smallest_window_overlap_last_day": smallest_overlaps(now - NEW_LOW_OVERLAP),
        "league_matches_counted_by_ea_but_not_stored": [
            {"after": s.after, "before": s.before, "missing": s.missing}
            for s in league_shortfalls(
                league, [(seen, games) for first, last, games in readings for seen in (first, last)]
            )
        ],
    }


def _attention(report: dict[str, Any], settings: Settings, now: datetime) -> list[str]:
    """Short codes for alerts. An empty list does not prove that every match was stored."""
    found = []
    if not report["healthy"]:
        found.append("no_recent_sync")
    # A sync alone is not a finished job: member totals or the season counter may be missing.
    if report["last_run"] and report["last_run"]["status"] in ("partial", "failed", "interrupted"):
        found.append("incomplete_run")
    if report["waiting_until"] and now < report["waiting_until"]:
        found.append("refused_by_ea")
    if report["repeatedly_refused"]:
        found.append("repeatedly_refused_by_ea")
    if any(
        known is not None and known <= LOW_OVERLAP
        for known in report["smallest_window_overlap_last_day"].values()
    ):
        found.append("low_window_overlap")
    if report["matches_awaiting_classification"]:
        found.append("classification_behind")
    until = report["unattended_until"]
    if until and now < until <= now + ENDING_SOON:
        found.append("authorization_ends_soon")
    if any(gap["detected_at"] >= now - NEW_LOSS for gap in report["suspected_gaps"]):
        found.append("new_window_gap")
    if any(
        loss["before"] >= now - NEW_LOSS
        for loss in report["league_matches_counted_by_ea_but_not_stored"]
    ):
        found.append("new_league_shortfall")
    if report["unresolved_rejected_matches"]:
        found.append("rejected_matches")
    slowest = max(settings.aggregate_interval_seconds, settings.poll_interval_seconds)
    oldest = now - timedelta(seconds=slowest * STALE_AFTER_INTERVALS)
    expected = {
        "clubs/overallStats",
        "currentSeasonLeaderboard/search",
        "members/stats",
        "members/career/stats",
        "club/playoffAchievements",
    }
    # Allow an initial grace period even if an endpoint has never succeeded.
    if any(
        report["snapshots_last_confirmed"].get(endpoint, report["first_successful_sync"] or now)
        < oldest
        for endpoint in expected
    ):
        found.append("stale_snapshots")
    return found
