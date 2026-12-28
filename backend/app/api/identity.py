"""Who may be shown, and which roster name belongs to whom. Every page asks here first.

EA's matches name people by ID. Its member list has names only, which can change, be reused or
be shared. A name therefore never proves an identity, and whenever it could belong to someone
who must not be shown, it is not shown.
"""

import unicodedata
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import (
    Club,
    ClubMatch,
    Match,
    MatchRevision,
    Player,
    PlayerMatchStats,
    PlayerStatSnapshot,
)


def same(name: str) -> str:
    """What two spellings of one name have in common. EA varies case, width and spacing."""
    return " ".join(unicodedata.normalize("NFKC", name).split()).casefold()


@dataclass
class _Person:
    name: str | None  # The latest one.
    first_match: datetime
    names: set[str] = field(default_factory=set)  # Every one ever stored, compared by `same`.


class People:
    """Everyone with a stored match for this club, and the latest member list."""

    def __init__(
        self, session: Session, club: Club, withdrawn: Iterable[str], informed_at: datetime | None
    ) -> None:
        self._people: dict[str, _Person] = {}
        used_name = PlayerMatchStats.raw["playername"].astext
        rows = session.execute(
            select(Player.ea_player_id, Player.gamertag, used_name, func.min(Match.played_at))
            .join(PlayerMatchStats, PlayerMatchStats.player_id == Player.id)
            .join(ClubMatch, ClubMatch.id == PlayerMatchStats.club_match_id)
            .join(Match, Match.id == ClubMatch.match_id)
            .where(ClubMatch.club_id == club.id)
            .group_by(Player.ea_player_id, Player.gamertag, used_name)
        )
        for ea_id, latest, used, first in rows:
            person = self._people.setdefault(ea_id, _Person(latest, first))
            person.first_match = min(person.first_match, first)
            person.names |= {same(name) for name in (latest, used) if name}
        # A corrected match keeps its new names only. The replaced payload has the old ones.
        for squad in session.scalars(
            select(MatchRevision.raw["players"][club.ea_club_id])
            .join(ClubMatch, ClubMatch.match_id == MatchRevision.match_id)
            .where(ClubMatch.club_id == club.id)
        ):
            for ea_id, raw in squad.items() if isinstance(squad, dict) else ():
                name = raw.get("playername") if isinstance(raw, dict) else None
                if ea_id in self._people and isinstance(name, str):
                    self._people[ea_id].names.add(same(name))

        self._owners: dict[str, set[str]] = defaultdict(set)
        for ea_id, person in self._people.items():
            for name in person.names:
                self._owners[name].add(ea_id)

        listed = {same(entry) for entry in withdrawn}
        self.hidden = {
            ea_id
            for ea_id, person in self._people.items()
            if same(ea_id) in listed or person.names & listed
        }
        self.unmatched_withdrawals = len(
            listed - {same(ea_id) for ea_id in self._people} - self._owners.keys()
        )
        self._roster = _member_names(session, club)
        told = None
        if informed_at is not None:
            told = {same(name) for name in _member_names(session, club, informed_at)}
            self.hidden |= {
                ea_id
                for ea_id, person in self._people.items()
                if person.first_match > informed_at
                and not any(n in told and self._owners[n] == {ea_id} for n in person.names)
            }
        # A name someone hidden ever used stays off the list, even if others use it as well.
        self._withheld = listed | {n for ea_id in self.hidden for n in self._people[ea_id].names}
        self._told = told

    @property
    def has_roster(self) -> bool:
        return bool(self._roster)

    def shared(self, ea_id: str) -> bool:
        """Whether someone else is or was called what this person is called now."""
        name = self._people[ea_id].name
        return name is not None and (
            len(self._owners[same(name)]) > 1
            or sum(same(member) == same(name) for member in self._roster) > 1
        )

    def squad(self) -> list[tuple[str, str | None]]:
        """The latest member list as (name, ID). An ID only where the name can mean nobody else."""
        used = Counter(same(name) for name in self._roster)
        members = []
        for name in self._roster:
            key = same(name)
            owners = self._owners.get(key, set())
            if key in self._withheld or not self._was_told(key, owners):
                continue
            [ea_id] = owners if len(owners) == 1 else [None]
            current = ea_id and self._people[ea_id].name
            certain = used[key] == 1 and current is not None and same(current) == key
            members.append((name, ea_id if certain else None))
        return members

    def shirts(self, numbers: Mapping[str, int]) -> dict[str, int]:
        """Numbers by ID, given for an ID or a name. A name counts only while it can mean one
        person, so whoever takes over a gamertag never takes over the number."""
        used = Counter(same(name) for name in self._roster)
        by_name: dict[str, set[int]] = defaultdict(set)
        for name, number in numbers.items():
            owners = self._owners.get(name, set())
            if name in self._people or len(owners) != 1:
                continue
            [ea_id] = owners
            # After a rename the old name still belongs to them, unless someone on the list has it.
            is_current = same(self._people[ea_id].name or "") == name
            if used[name] <= (1 if is_current else 0):
                by_name[ea_id].add(number)
        found = {ea_id: min(given) for ea_id, given in by_name.items() if len(given) == 1}
        found |= {ea_id: numbers[ea_id] for ea_id in self._people.keys() & numbers.keys()}
        return {ea_id: number for ea_id, number in found.items() if ea_id not in self.hidden}

    def _was_told(self, key: str, owners: set[str]) -> bool:
        # A visible owner has been told, although perhaps under an earlier name.
        return self._told is None or key in self._told or bool(owners)


def _member_names(session: Session, club: Club, before: datetime | None = None) -> list[str]:
    """The names in EA's member list, now or as it was at one moment."""
    query = select(PlayerStatSnapshot.raw).where(
        PlayerStatSnapshot.club_id == club.id,
        PlayerStatSnapshot.source_endpoint == "members/stats",
    )
    if before is not None:
        query = query.where(PlayerStatSnapshot.observed_at <= before)
    latest = query.order_by(PlayerStatSnapshot.observed_at.desc(), PlayerStatSnapshot.id.desc())
    roster = session.scalars(latest.limit(1)).first()
    return [member["name"] for member in roster["members"]] if roster else []
