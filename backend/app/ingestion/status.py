"""Freshness and completeness report."""

from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import Engine, func, select
from sqlalchemy.orm import Session

from app.config import Settings
from app.db.models import (
    Club,
    ClubMatch,
    ClubSnapshot,
    IngestionRun,
    Match,
    PlayerStatSnapshot,
    RejectedMatch,
)
from app.ingestion.collector import club_key

STALE_AFTER_INTERVALS = 3


def collection_status(engine: Engine, settings: Settings, now: datetime) -> dict[str, Any]:
    with Session(engine) as session:
        runs = select(IngestionRun).where(IngestionRun.club_key == club_key(settings))
        newest_first = runs.order_by(IngestionRun.started_at.desc(), IngestionRun.id.desc())
        last_run = session.scalars(newest_first.limit(1)).first()
        synced = select(
            func.min(IngestionRun.finished_at), func.max(IngestionRun.finished_at)
        ).where(IngestionRun.club_key == club_key(settings), IngestionRun.matches_synced)
        first_sync, last_sync = session.execute(synced).one()
        gap_runs = session.scalars(
            newest_first.where(func.jsonb_array_length(IngestionRun.suspected_gaps) > 0).limit(20)
        ).all()

        max_age = timedelta(seconds=settings.poll_interval_seconds * STALE_AFTER_INTERVALS)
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
        return report
