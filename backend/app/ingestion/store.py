"""Idempotent writes. Callers own the transaction."""

from datetime import datetime
from typing import Any

from sqlalchemy import func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.db.models import (
    Club,
    ClubMatch,
    ClubMembership,
    ClubSnapshot,
    Match,
    MatchRevision,
    OpponentSnapshot,
    Player,
    PlayerMatchStats,
    PlayerStatSnapshot,
    RejectedMatch,
)
from app.ea.parsing import MatchParseError, ParsedMatch, ParsedPlayer, content_hash, parse_match

INSERTED, UPDATED, UNCHANGED = "inserted", "updated", "unchanged"


def upsert_club(
    session: Session, *, edition: str, platform: str, ea_club_id: str, name: str, now: datetime
) -> int:
    statement = insert(Club).values(
        edition=edition,
        platform=platform,
        ea_club_id=ea_club_id,
        name=name,
        created_at=now,
        verified_at=now,
    )
    return session.scalars(
        statement.on_conflict_do_update(
            index_elements=["edition", "platform", "ea_club_id"],
            set_={"name": statement.excluded.name, "verified_at": statement.excluded.verified_at},
        ).returning(Club.id)
    ).one()


def store_match(
    session: Session,
    club: Club,
    parsed: ParsedMatch,
    match_type: str,
    now: datetime,
    *,
    recovery: bool = False,
) -> tuple[str, int]:
    """Store a match, the club's view of it and its players.

    Returns the outcome and the number of player rows added. Existing rows are only touched
    when EA's payload changed, and then a known value is never replaced by an unknown one.
    """
    identity = {
        "edition": club.edition,
        "platform": club.platform,
        "ea_match_id": parsed.ea_match_id,
    }
    match_id = session.scalar(
        insert(Match)
        .values(
            **identity,
            played_at=parsed.played_at,
            api_match_type=match_type,
            first_seen_at=now,
            content_hash=parsed.content_hash,
            raw=parsed.raw,
        )
        .on_conflict_do_nothing(index_elements=list(identity))
        .returning(Match.id)
    )
    outcome = INSERTED
    if match_id is None:
        match = session.scalars(select(Match).filter_by(**identity).with_for_update()).one()
        match_id = match.id
        if match.api_match_type != match_type:
            raise MatchParseError("matchId already stored under another category")
        known = session.scalar(
            select(ClubMatch.id).where(ClubMatch.match_id == match_id, ClubMatch.club_id == club.id)
        )
        # Recovery fills holes only. An older rejected copy has no authority to revise
        # accepted facts, even if the corrected match has left the recent window.
        if recovery:
            if known is not None:
                return UNCHANGED, 0
            parsed = parse_match(match.raw, club.ea_club_id)
        changed = match.content_hash != parsed.content_hash
        if known is not None and not changed:
            return UNCHANGED, 0
        if known is not None:
            outcome = UPDATED
        if changed:
            _archive_payload(session, match, now)
            match.content_hash = parsed.content_hash
            match.raw = parsed.raw
            match.played_at = parsed.played_at
            session.flush()

            # The hash is shared. Other tracked sides would otherwise skip this revision
            # forever on their next poll. Never create a new view for an untracked opponent.
            others = session.scalars(
                select(Club)
                .join(ClubMatch)
                .where(ClubMatch.match_id == match_id, Club.id != club.id)
            )
            for other in others:
                if isinstance(parsed.raw["clubs"].get(other.ea_club_id), dict):
                    view = parse_match(parsed.raw, other.ea_club_id)
                    _store_view(session, match_id, other, view)

    return outcome, _store_view(session, match_id, club, parsed)


def _store_view(session: Session, match_id: int, club: Club, parsed: ParsedMatch) -> int:
    club_match_id = _upsert(
        session,
        ClubMatch,
        {"match_id": match_id, "club_id": club.id},
        parsed.club,
    )
    players_before = session.scalar(
        select(func.count()).where(PlayerMatchStats.club_match_id == club_match_id)
    )
    for player in parsed.players:
        player_id = _upsert_player(session, club, player, parsed.played_at)
        _upsert(
            session,
            PlayerMatchStats,
            {"club_match_id": club_match_id, "player_id": player_id},
            player.stats,
        )
    players_after = session.scalar(
        select(func.count()).where(PlayerMatchStats.club_match_id == club_match_id)
    )
    return players_after - players_before


def _archive_payload(session: Session, match: Match, now: datetime) -> None:
    session.execute(
        insert(MatchRevision)
        .values(match_id=match.id, content_hash=match.content_hash, replaced_at=now, raw=match.raw)
        .on_conflict_do_nothing(index_elements=["match_id", "content_hash"])
    )


def _upsert(session: Session, model: Any, key: dict[str, Any], values: dict[str, Any]) -> int:
    """Insert, or update while keeping existing values where the new one is unknown."""
    statement = insert(model).values(**key, **values)
    return session.scalars(
        statement.on_conflict_do_update(
            index_elements=list(key),
            set_={
                column: func.coalesce(statement.excluded[column], getattr(model, column))
                for column in values
            },
        ).returning(model.id)
    ).one()


def _upsert_player(session: Session, club: Club, player: ParsedPlayer, played_at: datetime) -> int:
    identity = {
        "edition": club.edition,
        "platform": club.platform,
        "ea_player_id": player.ea_player_id,
    }
    statement = insert(Player).values(
        **identity, gamertag=player.gamertag, gamertag_as_of=played_at
    )
    session.execute(
        statement.on_conflict_do_update(
            index_elements=list(identity),
            set_={
                "gamertag": statement.excluded.gamertag,
                "gamertag_as_of": statement.excluded.gamertag_as_of,
            },
            where=(
                Player.gamertag.is_(None)
                | (Player.gamertag_as_of <= statement.excluded.gamertag_as_of)
            )
            & statement.excluded.gamertag.is_not(None),
        )
    )
    player_id = session.scalars(select(Player.id).filter_by(**identity)).one()

    membership = insert(ClubMembership).values(
        club_id=club.id, player_id=player_id, first_seen_at=played_at, last_seen_at=played_at
    )
    session.execute(
        membership.on_conflict_do_update(
            index_elements=["club_id", "player_id"],
            set_={
                "first_seen_at": func.least(
                    ClubMembership.first_seen_at, membership.excluded.first_seen_at
                ),
                "last_seen_at": func.greatest(
                    ClubMembership.last_seen_at, membership.excluded.last_seen_at
                ),
            },
        )
    )
    return player_id


def update_active_members(session: Session, club_id: int, gamertags: set[str]) -> None:
    """Flag memberships by whether the player's gamertag is in EA's current member list."""
    session.execute(
        update(ClubMembership)
        .where(ClubMembership.club_id == club_id, ClubMembership.player_id == Player.id)
        .values(is_active=Player.gamertag.in_(gamertags))
        .execution_options(synchronize_session=False)
    )


def store_snapshot(
    session: Session,
    model: type[ClubSnapshot] | type[PlayerStatSnapshot],
    *,
    club_id: int,
    endpoint: str,
    raw: Any,
    now: datetime,
    values: dict[str, Any] | None = None,
) -> bool:
    """Record a snapshot if it differs from the latest one; otherwise extend that one."""
    latest = session.scalars(
        select(model)
        .where(model.club_id == club_id, model.source_endpoint == endpoint)
        .order_by(model.observed_at.desc(), model.id.desc())
        .limit(1)
    ).first()
    if latest is not None and latest.raw == raw:
        latest.last_observed_at = max(latest.last_observed_at, now)
        return False
    session.add(
        model(
            club_id=club_id,
            source_endpoint=endpoint,
            observed_at=now,
            last_observed_at=now,
            raw=raw,
            **(values or {}),
        )
    )
    return True


def reject_match(
    session: Session, club_id: int, match_type: str, raw: Any, error: str, now: datetime
) -> bool:
    """Keep an unusable match for later. Returns whether it had not been seen before."""
    statement = (
        insert(RejectedMatch)
        .values(
            club_id=club_id,
            api_match_type=match_type,
            content_hash=content_hash(raw),
            error=error,
            first_seen_at=now,
            raw=raw,
        )
        .on_conflict_do_nothing(index_elements=["club_id", "api_match_type", "content_hash"])
        .returning(RejectedMatch.id)
    )
    return session.scalar(statement) is not None


def inspect_window(
    session: Session, club: Club, match_type: str, fetched: list[ParsedMatch]
) -> tuple[dict[str, str], dict[str, Any] | None]:
    """Fetch only hashes for this club's views. A disjoint newer window suggests a gap."""
    if not fetched:
        return {}, None
    known = (
        select(Match.ea_match_id, Match.content_hash)
        .join(ClubMatch, ClubMatch.match_id == Match.id)
        .where(
            ClubMatch.club_id == club.id,
            Match.edition == club.edition,
            Match.platform == club.platform,
            Match.api_match_type == match_type,
        )
    )
    ids = [match.ea_match_id for match in fetched]
    overlap = dict(session.execute(known.where(Match.ea_match_id.in_(ids))).all())
    if overlap:
        return overlap, None
    newest = session.scalar(known.with_only_columns(func.max(Match.played_at)))
    oldest_fetched = min(match.played_at for match in fetched)
    if newest is None or oldest_fetched <= newest:
        return {}, None
    return {}, {
        "match_type": match_type,
        "after": newest.isoformat(),
        "before": oldest_fetched.isoformat(),
    }


def has_matches(session: Session, club_id: int, match_type: str) -> bool:
    return (
        session.scalar(
            select(ClubMatch.id)
            .join(Match, Match.id == ClubMatch.match_id)
            .where(ClubMatch.club_id == club_id, Match.api_match_type == match_type)
            .limit(1)
        )
        is not None
    )


def last_observed(
    session: Session,
    model: type[ClubSnapshot] | type[PlayerStatSnapshot],
    club_id: int,
    endpoint: str,
) -> datetime | None:
    return session.scalar(
        select(func.max(model.last_observed_at)).where(
            model.club_id == club_id, model.source_endpoint == endpoint
        )
    )


def unresolved_rejections(session: Session, club_id: int) -> list[RejectedMatch]:
    return list(
        session.scalars(
            select(RejectedMatch).where(
                RejectedMatch.club_id == club_id,
                RejectedMatch.resolved_at.is_(None),
            )
        )
    )


def opponents_to_observe(
    session: Session, club_id: int, *, since: datetime, until: datetime, limit: int
) -> list[tuple[int, str]]:
    """Recent matches whose opponent has not been observed yet, newest first."""
    rows = session.execute(
        select(ClubMatch.id, ClubMatch.opponent_ea_club_id)
        .join(Match, Match.id == ClubMatch.match_id)
        .outerjoin(OpponentSnapshot, OpponentSnapshot.club_match_id == ClubMatch.id)
        .where(
            ClubMatch.club_id == club_id,
            ClubMatch.opponent_ea_club_id.is_not(None),
            Match.played_at.between(since, until),
            OpponentSnapshot.id.is_(None),
        )
        .order_by(Match.played_at.desc())
        .limit(limit)
    )
    return [(club_match_id, opponent_id) for club_match_id, opponent_id in rows]


def store_opponent(
    session: Session, club_match_id: int, raw: Any, skill_rating: int | None, now: datetime
) -> None:
    session.execute(
        insert(OpponentSnapshot)
        .values(club_match_id=club_match_id, observed_at=now, skill_rating=skill_rating, raw=raw)
        .on_conflict_do_nothing(index_elements=["club_match_id"])
    )
