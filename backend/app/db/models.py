"""Database schema. All timestamps are timezone-aware UTC.

Nullable statistic columns mean "EA did not report a usable value"; they are never zero-filled.
"""

from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    MetaData,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    metadata = MetaData(
        naming_convention={
            "ix": "ix_%(table_name)s_%(column_0_N_name)s",
            "uq": "uq_%(table_name)s_%(column_0_N_name)s",
            "ck": "ck_%(table_name)s_%(constraint_name)s",
            "fk": "fk_%(table_name)s_%(column_0_name)s",
            "pk": "pk_%(table_name)s",
        }
    )
    type_annotation_map = {  # noqa: RUF012
        datetime: DateTime(timezone=True),
        dict[str, Any]: JSONB,
        list[Any]: JSONB,
        Any: JSONB,
    }


class Club(Base):
    __tablename__ = "clubs"
    __table_args__ = (UniqueConstraint("edition", "platform", "ea_club_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    edition: Mapped[str] = mapped_column(String(16))
    platform: Mapped[str] = mapped_column(String(32))
    ea_club_id: Mapped[str] = mapped_column(String(32))
    name: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime]
    # Last time EA confirmed this ID exists on this platform.
    verified_at: Mapped[datetime]


class Player(Base):
    """Identity is EA's player ID; the gamertag is only the latest known display name."""

    __tablename__ = "players"
    __table_args__ = (UniqueConstraint("edition", "platform", "ea_player_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    edition: Mapped[str] = mapped_column(String(16))
    platform: Mapped[str] = mapped_column(String(32))
    ea_player_id: Mapped[str] = mapped_column(String(32))
    gamertag: Mapped[str | None] = mapped_column(Text)
    # When the match that supplied the gamertag was played, so old data cannot undo a rename.
    gamertag_as_of: Mapped[datetime]


class ClubMembership(Base):
    __tablename__ = "club_memberships"
    __table_args__ = (UniqueConstraint("club_id", "player_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    club_id: Mapped[int] = mapped_column(ForeignKey("clubs.id"))
    player_id: Mapped[int] = mapped_column(ForeignKey("players.id"), index=True)
    first_seen_at: Mapped[datetime]
    last_seen_at: Mapped[datetime]
    # Null until a member list has been fetched. Matched by gamertag: that list has no IDs.
    is_active: Mapped[bool | None]


class Match(Base):
    __tablename__ = "matches"
    __table_args__ = (UniqueConstraint("edition", "platform", "ea_match_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    edition: Mapped[str] = mapped_column(String(16))
    platform: Mapped[str] = mapped_column(String(32))
    ea_match_id: Mapped[str] = mapped_column(String(32))
    played_at: Mapped[datetime] = mapped_column(index=True)
    # The category requested from EA. EA files promotion/relegation games under leagueMatch.
    api_match_type: Mapped[str] = mapped_column(String(32))
    first_seen_at: Mapped[datetime]
    content_hash: Mapped[str] = mapped_column(String(64))
    raw: Mapped[dict[str, Any]]


class MatchRevision(Base):
    """A match payload that EA later replaced with a different one."""

    __tablename__ = "match_revisions"
    __table_args__ = (UniqueConstraint("match_id", "content_hash"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    match_id: Mapped[int] = mapped_column(ForeignKey("matches.id"))
    content_hash: Mapped[str] = mapped_column(String(64))
    replaced_at: Mapped[datetime]
    raw: Mapped[dict[str, Any]]


class ClubMatch(Base):
    __tablename__ = "club_matches"
    __table_args__ = (
        UniqueConstraint("match_id", "club_id"),
        CheckConstraint("result in ('win', 'loss', 'draw')", name="result"),
        CheckConstraint("result_source in ('ea', 'score')", name="result_source"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    match_id: Mapped[int] = mapped_column(ForeignKey("matches.id"))
    club_id: Mapped[int] = mapped_column(ForeignKey("clubs.id"), index=True)
    opponent_ea_club_id: Mapped[str | None] = mapped_column(String(32))
    opponent_name: Mapped[str | None] = mapped_column(Text)
    goals_for: Mapped[int | None]
    goals_against: Mapped[int | None]
    result: Mapped[str | None] = mapped_column(String(8))
    # 'ea' = EA's win/loss/tie flags; 'score' = derived from goals (EA sets no flags on friendlies).
    result_source: Mapped[str | None] = mapped_column(String(8))
    won_by_dnf: Mapped[bool | None]
    lost_by_dnf: Mapped[bool | None]


class PlayerMatchStats(Base):
    __tablename__ = "player_match_stats"
    __table_args__ = (UniqueConstraint("club_match_id", "player_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    club_match_id: Mapped[int] = mapped_column(ForeignKey("club_matches.id"))
    player_id: Mapped[int] = mapped_column(ForeignKey("players.id"), index=True)
    position: Mapped[str | None] = mapped_column(String(32))
    rating: Mapped[Decimal | None] = mapped_column(Numeric(4, 2))
    goals: Mapped[int | None]
    assists: Mapped[int | None]
    shots: Mapped[int | None]
    passes_attempted: Mapped[int | None]
    passes_completed: Mapped[int | None]
    tackles_attempted: Mapped[int | None]
    tackles_completed: Mapped[int | None]
    saves: Mapped[int | None]
    goals_conceded: Mapped[int | None]
    clean_sheet_defender: Mapped[bool | None]
    clean_sheet_goalkeeper: Mapped[bool | None]
    red_cards: Mapped[int | None]
    seconds_played: Mapped[int | None]
    man_of_the_match: Mapped[bool | None]
    raw: Mapped[dict[str, Any]]


class RejectedMatch(Base):
    """A match that could not be normalized, kept because EA soon stops serving it."""

    __tablename__ = "rejected_matches"
    __table_args__ = (
        UniqueConstraint("club_id", "api_match_type", "content_hash"),
        Index(
            "ix_rejected_matches_unresolved",
            "club_id",
            postgresql_where=text("resolved_at IS NULL"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    club_id: Mapped[int] = mapped_column(ForeignKey("clubs.id"))
    api_match_type: Mapped[str] = mapped_column(String(32))
    content_hash: Mapped[str] = mapped_column(String(64))
    error: Mapped[str] = mapped_column(Text)
    first_seen_at: Mapped[datetime]
    resolved_at: Mapped[datetime | None]
    raw: Mapped[Any]


class ClubSnapshot(Base):
    """Club progression as one endpoint reported it, unchanged from observed_at to
    last_observed_at. A new row is written only when the response changes."""

    __tablename__ = "club_snapshots"
    __table_args__ = (Index(None, "club_id", "source_endpoint", "observed_at"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    club_id: Mapped[int] = mapped_column(ForeignKey("clubs.id"))
    source_endpoint: Mapped[str] = mapped_column(String(64))
    observed_at: Mapped[datetime]
    last_observed_at: Mapped[datetime]
    # EA's code. Its mapping to the in-game division has not been validated.
    division_code: Mapped[int | None]
    # Not the in-game division points.
    leaderboard_points: Mapped[int | None]
    games_played: Mapped[int | None]
    wins: Mapped[int | None]
    losses: Mapped[int | None]
    ties: Mapped[int | None]
    promotions: Mapped[int | None]
    relegations: Mapped[int | None]
    win_streak: Mapped[int | None]
    unbeaten_streak: Mapped[int | None]
    skill_rating: Mapped[int | None]
    raw: Mapped[Any]


class PlayerStatSnapshot(Base):
    """Raw member totals. source_endpoint keeps current-season and career scopes apart."""

    __tablename__ = "player_stat_snapshots"
    __table_args__ = (Index(None, "club_id", "source_endpoint", "observed_at"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    club_id: Mapped[int] = mapped_column(ForeignKey("clubs.id"))
    source_endpoint: Mapped[str] = mapped_column(String(64))
    observed_at: Mapped[datetime]
    last_observed_at: Mapped[datetime]
    raw: Mapped[Any]


class OpponentSnapshot(Base):
    """An opponent's club totals soon after a match, which may already reflect the match itself.
    Nothing adds rows since 2026-12-28, because collection covers the intended club only."""

    __tablename__ = "opponent_snapshots"

    id: Mapped[int] = mapped_column(primary_key=True)
    club_match_id: Mapped[int] = mapped_column(ForeignKey("club_matches.id"), unique=True)
    observed_at: Mapped[datetime]
    skill_rating: Mapped[int | None]
    raw: Mapped[dict[str, Any]]


class MatchClassification(Base):
    """One conclusion about a club's match. Rows are never changed: a new conclusion is
    appended, and the latest row per match and aspect is the current one."""

    __tablename__ = "match_classifications"
    __table_args__ = (
        CheckConstraint(
            "certainty in ('verified', 'inferred', 'ambiguous', 'unavailable')", name="certainty"
        ),
        CheckConstraint(
            "(value is null) = (certainty in ('ambiguous', 'unavailable'))", name="value"
        ),
        Index(None, "club_match_id", "aspect", "id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    club_match_id: Mapped[int] = mapped_column(ForeignKey("club_matches.id"))
    aspect: Mapped[str] = mapped_column(String(16))  # category, completion, phase, progression
    value: Mapped[str | None] = mapped_column(String(32))
    certainty: Mapped[str] = mapped_column(String(16))
    source: Mapped[str | None] = mapped_column(String(16))  # api, rules or owner
    evidence: Mapped[dict[str, Any]]
    rule_version: Mapped[str] = mapped_column(String(32))
    classified_at: Mapped[datetime]


class IngestionRun(Base):
    __tablename__ = "ingestion_runs"
    __table_args__ = (
        CheckConstraint(
            "status in ('running', 'success', 'partial', 'failed', 'interrupted')", name="status"
        ),
        Index(None, "club_key", "started_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    # edition/platform/EA club ID: known even when the club could not be resolved.
    club_key: Mapped[str] = mapped_column(String(96))
    club_id: Mapped[int | None] = mapped_column(ForeignKey("clubs.id"))
    started_at: Mapped[datetime]
    finished_at: Mapped[datetime | None]
    status: Mapped[str] = mapped_column(String(16))
    # True when every match category was fetched and stored: the "last successful sync".
    matches_synced: Mapped[bool] = mapped_column(server_default=text("false"))
    matches_inserted: Mapped[int] = mapped_column(server_default="0")
    matches_updated: Mapped[int] = mapped_column(server_default="0")
    matches_rejected: Mapped[int] = mapped_column(server_default="0")
    player_stats_inserted: Mapped[int] = mapped_column(server_default="0")
    snapshots_inserted: Mapped[int] = mapped_column(server_default="0")
    endpoint_results: Mapped[dict[str, Any]] = mapped_column(server_default="{}")
    suspected_gaps: Mapped[list[Any]] = mapped_column(server_default="[]")
    error_summary: Mapped[str | None] = mapped_column(Text)
    # Set when EA refused or rate limited us. No cycle calls EA again before this time.
    retry_at: Mapped[datetime | None]
