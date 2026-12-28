"""Read-only views of the stored evidence. They describe and never score, rank or credit."""

import logging
from collections import Counter, defaultdict
from collections.abc import Iterable
from datetime import datetime
from typing import Any

from sqlalchemy import Engine, func, select
from sqlalchemy.orm import Session, defer

from app.api import schemas as s
from app.api.identity import People, same
from app.config import SYNTHETIC, AppSettings
from app.db.models import (
    Club,
    ClubMatch,
    ClubMembership,
    ClubSnapshot,
    Match,
    MatchRevision,
    Player,
    PlayerMatchStats,
)
from app.ea.parsing import player_statistics
from app.ingestion.status import collection_status
from app.judging.classification import compare_classifications
from app.judging.participation import assess, human_players, match_clock, measure
from app.judging.policy import MatchKey
from app.judging.statistics import CATALOGUE, DECLARED, FINGERPRINT, VERIFIED
from app.judging.validation import resolve_screens

# Other statistics have unproven meanings and appear only in the catalogue.
SHOWN = {c.name for c in CATALOGUE if c.status in (VERIFIED, "named_only")}
log = logging.getLogger(__name__)

UNKNOWN = s.Conclusion(value=None, certainty="unavailable")


class NotFoundError(LookupError):
    pass


class Archive:
    def __init__(self, engine: Engine, settings: AppSettings) -> None:
        self._engine = engine.execution_options(isolation_level="REPEATABLE READ")
        self._settings = settings
        self._hold_after = min(DECLARED, settings.app_hold_after or DECLARED)
        # The owner has not decided whether EA's opinion of real players is shown.
        self._shows_rating = settings.app_show_ea_rating or settings.ea_game_edition == SYNTHETIC
        self._withdrawn = _listed(settings.app_hidden_players)
        self._unmatched: int | None = None
        self._squad_last = {same(n): i for i, n in enumerate(_listed(settings.app_squad_last))}
        self._shirts = _shirt_numbers(settings.app_shirt_numbers)

    # --- Pages ---------------------------------------------------------------------------

    def overview(self, now: datetime) -> s.Overview:
        # All panels must see the same ingest, even during a correction.
        with self._engine.begin() as connection, Session(connection) as session:
            report = collection_status(connection, self._settings, now)
            club = self._club(session)
            views = self._views(session, club)
            season = session.scalars(
                select(ClubSnapshot)
                .where(
                    ClubSnapshot.club_id == club.id,
                    ClubSnapshot.source_endpoint == "currentSeasonLeaderboard/search",
                    ClubSnapshot.games_played.is_not(None),
                )
                .order_by(ClubSnapshot.observed_at.desc(), ClubSnapshot.id.desc())
                .limit(1)
            ).first()
            shown = self._appearances(session, club, views, self._people(session, club))
            return s.Overview(
                club=club.name,
                coverage=s.Coverage(
                    last_sync=report["last_successful_sync"],
                    first_sync=report["first_successful_sync"],
                    up_to_date=report["healthy"],
                    waiting_until=report["waiting_until"],
                    attention=report["attention"],
                    window_gaps=[
                        s.Gap(start=g["after"], end=g["before"], category=_category(g))
                        for g in report["suspected_gaps"]
                    ],
                    league_shortfalls=[
                        s.Shortfall(start=x["after"], end=x["before"], missing=x["missing"])
                        for x in report["league_matches_counted_by_ea_but_not_stored"]
                    ],
                    interruptions=[
                        s.Period(start=x["from"], end=x["to"])
                        for x in report["interruptions_last_30_days"]
                    ],
                    rejected_matches=report["unresolved_rejected_matches"],
                ),
                records=_records(views),
                season=season
                and s.SeasonCounter(
                    games=season.games_played,
                    wins=season.wins,
                    draws=season.ties,
                    losses=season.losses,
                    last_confirmed=season.last_observed_at,
                ),
                evidence=self._count(a for own in shown.values() for a in own),
            )

    def matches(
        self,
        offset: int,
        limit: int,
        category: str | None = None,
        result: str | None = None,
        start: datetime | None = None,
        end: datetime | None = None,
    ) -> s.MatchPage:
        where = []
        if category:
            where.append(Match.api_match_type == f"{category}Match")
        if result:
            known = None if result == "unknown" else result
            where.append(ClubMatch.result.is_not_distinct_from(known))
        if start:
            where.append(Match.played_at >= start)
        if end:
            where.append(Match.played_at < end)
        with Session(self._engine) as session:
            club = self._club(session)
            first, last = session.execute(
                select(func.min(Match.played_at), func.max(Match.played_at))
                .join(ClubMatch, ClubMatch.match_id == Match.id)
                .where(ClubMatch.club_id == club.id)
            ).one()
            found = self._views(session, club, *where, options=[defer(Match.raw)])
            # Payloads are large, so only this page's are read, all at once.
            wanted = [match.id for _, match in found[::-1][offset : offset + limit]]
            page = self._views(session, club, Match.id.in_(wanted))[::-1]
            return s.MatchPage(
                total=len(found),
                offset=offset,
                first=first,
                last=last,
                records=_records(found),
                matches=self._summaries(session, club, page, self._people(session, club)),
            )

    def match(self, ea_match_id: str) -> s.MatchDetail:
        with Session(self._engine) as session:
            club = self._club(session)
            views = self._views(session, club, Match.ea_match_id == ea_match_id)
            if not views:
                raise NotFoundError("no such match")
            [(view, match)] = views
            revisions = session.scalars(
                select(MatchRevision.replaced_at)
                .where(MatchRevision.match_id == match.id)
                .order_by(MatchRevision.replaced_at)
            )
            people = self._people(session, club)
            key = MatchKey(match.edition, match.platform, match.ea_match_id)
            own = self._appearances(session, club, views, people)[view.id]
            return s.MatchDetail(
                club=club.name,
                match=self._summaries(session, club, views, people)[0],
                corrected_at=list(revisions),
                technical_pilot=key.award_exclusion is not None,
                shows_rating=self._shows_rating,
                appearances=sorted(
                    (a for a in own if a is not None),
                    key=lambda a: (a.player.casefold(), a.player_id),
                ),
            )

    def players(self) -> list[s.PlayerSummary]:
        with Session(self._engine) as session:
            club = self._club(session)
            found = self._player_summaries(session, club, self._people(session, club))
            return sorted(found.values(), key=lambda p: (p.name.casefold(), p.id))

    def squad(self) -> s.Squad:
        """EA's latest member list, including people without a stored match. Never an order of
        merit: alphabetical, except for the names the owner places last."""
        with Session(self._engine) as session:
            club = self._club(session)
            people = self._people(session, club)
            members = people.squad()
            shirts = people.shirts(self._shirts)
            if not people.has_roster:
                members = [
                    (p.name, p.id)
                    for p in self._player_summaries(session, club, people).values()
                    if p.current_member is not False
                ]
        place = self._squad_last
        members.sort(key=lambda m: (place.get(same(m[0]), -1), m[0].casefold(), m[0], m[1] or ""))
        return s.Squad(
            members=[
                s.SquadMember(name=name, id=ea_id, shirt=shirts.get(ea_id))
                for name, ea_id in members
            ],
            some_placed_last=any(same(name) in place for name, _ in members),
        )

    def player(self, ea_player_id: str, offset: int, limit: int) -> s.PlayerProfile:
        with Session(self._engine) as session:
            club = self._club(session)
            people = self._people(session, club)
            summary = self._player_summaries(session, club, people).get(ea_player_id)
            if summary is None:  # Hidden people are as absent as unknown ones.
                raise NotFoundError("no such player")
            views = self._views(session, club, player=ea_player_id)
            shown = self._appearances(session, club, views, people, player=ea_player_id)
            own = [(view, match, shown[view.id][0]) for view, match in reversed(views)]
            visible = [a for _, _, a in own if not a.held]
            return s.PlayerProfile(
                shows_rating=self._shows_rating,
                player=summary,
                positions=dict(
                    sorted(Counter(a.position or "unknown" for a in visible if _played(a)).items())
                ),
                recorded_seconds=sum(
                    a.recorded_seconds for a in visible if a.recorded_seconds is not None
                )
                if any(a.recorded_seconds is not None for a in visible)
                else None,
                evidence=self._count(a for _, _, a in own),
                offset=offset,
                appearances=[
                    s.PlayerAppearance(
                        match_id=match.ea_match_id,
                        played_at=match.played_at,
                        opponent=view.opponent_name,
                        goals_for=view.goals_for,
                        goals_against=view.goals_against,
                        appearance=a,
                    )
                    for view, match, a in own[offset : offset + limit]
                ],
            )

    # --- Queries -------------------------------------------------------------------------

    def _club(self, session: Session) -> Club:
        club = session.scalar(
            select(Club).filter_by(
                edition=self._settings.ea_game_edition,
                platform=self._settings.ea_platform,
                ea_club_id=self._settings.ea_club_id,
            )
        )
        if club is None:
            raise NotFoundError("the club has not been collected yet")
        return club

    def _people(self, session: Session, club: Club) -> People:
        people = People(session, club, self._withdrawn, self._settings.app_informed_at)
        if people.unmatched_withdrawals != self._unmatched:
            self._unmatched = people.unmatched_withdrawals
            if self._unmatched:
                # Perhaps someone without a match yet, perhaps a typing error.
                log.warning("%d entries of APP_HIDDEN_PLAYERS match nobody", self._unmatched)
        return people

    def _views(
        self, session: Session, club: Club, *where: Any, player: str | None = None, options=()
    ):
        """This club's matches, oldest first."""
        query = (
            select(ClubMatch, Match)
            .join(Match, Match.id == ClubMatch.match_id)
            .where(ClubMatch.club_id == club.id, *where)
            .order_by(Match.played_at, Match.id)
            .options(*options)
        )
        if player is not None:
            query = (
                query.join(PlayerMatchStats, PlayerMatchStats.club_match_id == ClubMatch.id)
                .join(Player, Player.id == PlayerMatchStats.player_id)
                .where(Player.ea_player_id == player)
            )
        return session.execute(query).all()

    def _player_summaries(
        self, session: Session, club: Club, people: People
    ) -> dict[str, s.PlayerSummary]:
        shirts = people.shirts(self._shirts)
        rows = session.execute(
            select(
                Player,
                ClubMembership.is_active,
                func.count(),
                func.min(Match.played_at),
                func.max(Match.played_at),
            )
            .join(PlayerMatchStats, PlayerMatchStats.player_id == Player.id)
            .join(ClubMatch, ClubMatch.id == PlayerMatchStats.club_match_id)
            .join(Match, Match.id == ClubMatch.match_id)
            .outerjoin(
                ClubMembership,
                (ClubMembership.player_id == Player.id)
                & (ClubMembership.club_id == ClubMatch.club_id),
            )
            .where(ClubMatch.club_id == club.id, Player.ea_player_id.not_in(people.hidden))
            .group_by(Player.id, ClubMembership.is_active)
        )
        return {
            player.ea_player_id: s.PlayerSummary(
                id=player.ea_player_id,
                name=_name(player),
                appearances=count,
                first=first,
                last=last,
                # The member list has names only. A shared name says nothing about this person.
                current_member=None if people.shared(player.ea_player_id) else active,
                shirt=shirts.get(player.ea_player_id),
            )
            for player, active, count, first, last in rows
        }

    def _summaries(
        self, session: Session, club: Club, views, people: People
    ) -> list[s.MatchSummary]:
        # Rechecks the conclusions, so an outdated one appears as unavailable, not as fact.
        concluded, _ = compare_classifications(session, club.id)
        shown = self._appearances(session, club, views, people)
        corrections = dict(
            session.execute(
                select(MatchRevision.match_id, func.count())
                .where(MatchRevision.match_id.in_([match.id for _, match in views]))
                .group_by(MatchRevision.match_id)
            ).all()
        )

        def conclusion(view: ClubMatch, aspect: str) -> s.Conclusion:
            row = concluded.get(view.id, {}).get(aspect)
            return s.Conclusion(value=row.value, certainty=row.certainty) if row else UNKNOWN

        return [
            s.MatchSummary(
                id=match.ea_match_id,
                played_at=match.played_at,
                opponent=view.opponent_name,
                goals_for=view.goals_for,
                goals_against=view.goals_against,
                result=view.result,
                result_from_score=view.result_source == "score",
                category=conclusion(view, "category"),
                completion=conclusion(view, "completion"),
                phase=conclusion(view, "phase"),
                corrections=corrections.get(match.id, 0),
                # Otherwise subtraction can expose the one person with zero time.
                people=human_players(match.raw, club.ea_club_id)
                if all(a is not None and not a.held for a in shown[view.id])
                else None,
                evidence=self._count(shown[view.id]),
            )
            for view, match in views
        ]

    def _appearances(
        self, session: Session, club: Club, views, people: People, player: str | None = None
    ) -> dict[int, list[s.Appearance | None]]:
        """Our players per match. None stands for someone who may not be shown."""
        matches = {view.id: match for view, match in views}
        current, rejected, _ = resolve_screens(
            session, club.id, {m.ea_match_id: m for m in matches.values()}, club.ea_club_id
        )
        # A blank template, unrelated note or rejected correction cannot release a row.
        known = {c.name for c in CATALOGUE}
        transcribed = {
            key
            for key, (_, screen, _) in current.items()
            if key not in rejected
            and any(
                name in known and value is not None for name, value in screen.statistics.items()
            )
        }
        query = (
            select(PlayerMatchStats, Player)
            .join(Player, Player.id == PlayerMatchStats.player_id)
            .where(PlayerMatchStats.club_match_id.in_(matches))
        )
        if player is not None:
            query = query.where(Player.ea_player_id == player)
        clocks = {view_id: match_clock(match.raw) for view_id, match in matches.items()}
        found = defaultdict(list)
        for stats, person in session.execute(query):
            match = matches[stats.club_match_id]
            if person.ea_player_id in people.hidden:
                found[stats.club_match_id].append(None)
                continue
            held = (
                match.played_at >= self._hold_after
                and (match.ea_match_id, person.ea_player_id) not in transcribed
            )
            appearance = s.Appearance(
                player_id=person.ea_player_id, player=_name(person), held=held
            )
            if not held:
                squads = match.raw.get("players")
                squad = squads.get(club.ea_club_id) if isinstance(squads, dict) else None
                if isinstance(squad, dict) and squad.get(person.ea_player_id) == stats.raw:
                    _describe(appearance, stats, clocks[stats.club_match_id])
                    if not self._shows_rating:
                        appearance.ea_rating = appearance.ea_man_of_the_match = None
                else:
                    appearance.evidence = "removed_by_correction"
            found[stats.club_match_id].append(appearance)
        return found

    @staticmethod
    def _count(appearances: Iterable[s.Appearance | None]) -> s.EvidenceCounts:
        states: Counter[str] = Counter()
        held = withdrawn = 0
        for appearance in appearances:
            if appearance is None:
                withdrawn += 1
            elif appearance.held:
                held += 1
            else:
                states[appearance.evidence or "unknown"] += 1
        return s.EvidenceCounts(states=dict(sorted(states.items())), held=held, withdrawn=withdrawn)


def catalogue() -> s.Catalogue:
    families = defaultdict(list)
    for statistic in CATALOGUE:
        if statistic.family:
            families[statistic.family].append(statistic.name)
    return s.Catalogue(
        fingerprint=FINGERPRINT,
        statistics=[
            s.Definition(
                name=c.name,
                area=c.area,
                status=c.status,
                sources=bool(c.codes) + bool(c.named),
                shown=c.name in SHOWN,
                overlaps_with=[n for n in families.get(c.family, []) if n != c.name],
            )
            for c in CATALOGUE
        ],
    )


def _describe(appearance: s.Appearance, stats: PlayerMatchStats, clock: int | None) -> None:
    participation = assess(stats.raw, clock)
    named = player_statistics(stats.raw)
    played = participation.status == "played"
    appearance.evidence = participation.statistics if played else participation.status
    appearance.position = named["position"]
    appearance.recorded_seconds = named["seconds_played"]
    appearance.possible_early_exit = participation.left_early
    if played:  # EA fills in 3.00 when it recorded no time.
        appearance.ea_rating = None if named["rating"] is None else float(named["rating"])
        appearance.ea_man_of_the_match = named["man_of_the_match"]
    appearance.statistics = [
        s.Statistic(
            name=name,
            state=_state(found),
            value=found["value"],
            named=found["named"],
            events=found["events"],
        )
        for name, found in measure(stats.raw, participation).items()
        if name in SHOWN
    ]


def _state(found: dict[str, Any]) -> str:
    if found["value"] is not None:
        return "agreed"
    if found["named"] is None and found["events"] is None:
        return "missing"
    return "one_source" if None in (found["named"], found["events"]) else "disputed"


def _played(appearance: s.Appearance) -> bool:
    return bool(appearance.recorded_seconds)


def _records(views) -> list[s.Record]:
    by_category = defaultdict(list)
    for view, match in views:
        by_category[match.api_match_type.removesuffix("Match")].append((view, match))
    records = []
    for category, own in sorted(by_category.items()):
        results = Counter(view.result for view, _ in own)
        scored = [v for v, _ in own if v.goals_for is not None and v.goals_against is not None]
        records.append(
            s.Record(
                category=category,
                matches=len(own),
                first=own[0][1].played_at,
                last=own[-1][1].played_at,
                wins=results["win"],
                draws=results["draw"],
                losses=results["loss"],
                unknown=results[None],
                goals_for=sum(v.goals_for for v in scored),
                goals_against=sum(v.goals_against for v in scored),
                matches_with_score=len(scored),
                clean_sheets=sum(v.goals_against == 0 for v in scored),
            )
        )
    return records


def _category(gap: dict[str, Any]) -> str:
    return gap["match_type"].removesuffix("Match")


def _listed(setting: str) -> list[str]:
    return [part.strip() for part in setting.split(",") if part.strip()]


def _shirt_numbers(setting: str) -> dict[str, int]:
    entries = [entry.rsplit(":", 1) for entry in _listed(setting)]
    numbers = {same(who): int(number) for who, number in entries}
    if len(numbers) != len(entries):
        raise ValueError("APP_SHIRT_NUMBERS gives one person two numbers")
    return numbers


def _name(player: Player) -> str:
    return player.gamertag or f"Unnamed player {player.ea_player_id}"
