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

from sqlalchemy import cast, func, select
from sqlalchemy.dialects.postgresql import JSONB, JSONPATH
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
    entered_as: set[str] = field(default_factory=set)  # Those in their first match.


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
        used_at: list[tuple[str, str, datetime]] = []
        for ea_id, latest, used, first in rows:
            person = self._people.setdefault(ea_id, _Person(latest, first))
            person.first_match = min(person.first_match, first)
            person.names |= {same(name) for name in (latest, used) if name}
            used_at.append((ea_id, same(used or ""), first))
        # A corrected match keeps its new names only. The replaced payload has the old ones.
        for squad, played_at in session.execute(
            select(MatchRevision.raw["players"][club.ea_club_id], Match.played_at)
            .join(ClubMatch, ClubMatch.match_id == MatchRevision.match_id)
            .join(Match, Match.id == MatchRevision.match_id)
            .where(ClubMatch.club_id == club.id)
        ):
            for ea_id, raw in squad.items() if isinstance(squad, dict) else ():
                name = raw.get("playername") if isinstance(raw, dict) else None
                if ea_id in self._people and isinstance(name, str):
                    self._people[ea_id].names.add(same(name))
                    used_at.append((ea_id, same(name), played_at))
        for ea_id, name, at in used_at:
            if at <= self._people[ea_id].first_match:
                self._people[ea_id].entered_as.add(name)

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
        self._notice = None
        if informed_at is not None:
            self._notice = _Notice(session, club, informed_at)
            self.hidden |= {
                ea_id
                for ea_id, person in self._people.items()
                if person.first_match > informed_at and not self._entered_told(ea_id, person)
            }
        # A name someone hidden ever used stays off the list, even if others use it as well.
        self._withheld = listed | {n for ea_id in self.hidden for n in self._people[ea_id].names}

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
            if self._notice and self._notice.ambiguous(name):
                continue
            [ea_id] = owners
            # After a rename the old name still belongs to them, unless someone on the list has it.
            is_current = same(self._people[ea_id].name or "") == name
            if used[name] <= (1 if is_current else 0):
                by_name[ea_id].add(number)
        found = {ea_id: min(given) for ea_id, given in by_name.items() if len(given) == 1}
        found |= {ea_id: numbers[ea_id] for ea_id in self._people.keys() & numbers.keys()}
        return {ea_id: number for ea_id, number in found.items() if ea_id not in self.hidden}

    def _entered_told(self, ea_id: str, person: _Person) -> bool:
        """Whether someone who first played after the notice was on the list it went to. Only the
        name of their first match can say so. One they adopt later may have been someone else's."""
        if len(person.entered_as) != 1:
            return False
        [name] = person.entered_as
        return self._owners[name] == {ea_id} and self._notice.covers(name, person.first_match)

    def _was_told(self, key: str, owners: set[str]) -> bool:
        """Whether an entry of the latest list can only be someone who was told. Its owners are
        visible, so they were."""
        if self._notice is None:
            return True
        if self._notice.ambiguous(key):
            return False
        current = {same(self._people[ea_id].name or "") for ea_id in owners}
        if key in current:
            return True
        # No match yet, or a name its owner gave up. The owner may be listed under the new one,
        # and then this entry is somebody else.
        listed = {same(name) for name in self._roster}
        return not current & listed and self._notice.covers(key)


class _Notice:
    """The member list that was told about the archive, and every list since."""

    def __init__(self, session: Session, club: Club, informed_at: datetime) -> None:
        lists = (
            PlayerStatSnapshot.club_id == club.id,
            PlayerStatSnapshot.source_endpoint == "members/stats",
        )
        told = select(func.max(PlayerStatSnapshot.observed_at)).where(
            *lists, PlayerStatSnapshot.observed_at <= informed_at
        )
        # The names alone. The totals next to them change with every match.
        names = func.jsonb_path_query_array(
            PlayerStatSnapshot.raw, cast("$.members[*].name", JSONPATH), type_=JSONB
        )
        rows = session.execute(
            select(PlayerStatSnapshot.observed_at, names)
            .where(
                *lists,
                PlayerStatSnapshot.observed_at
                >= func.coalesce(told.scalar_subquery(), informed_at),
            )
            .order_by(PlayerStatSnapshot.observed_at, PlayerStatSnapshot.id)
        )
        self._lists = [(at, Counter(same(name) for name in found)) for at, found in rows]
        # Without a list as old as the notice, no name can be shown to have been told.
        self._known = bool(self._lists) and self._lists[0][0] <= informed_at

    def ambiguous(self, name: str) -> bool:
        """Whether two members shared this name at the notice or later."""
        return any(used[name] > 1 for _, used in self._lists)

    def covers(self, name: str, until: datetime | None = None) -> bool:
        """Whether this name was told and has meant the same one member since. After a gap in the
        lists somebody else may have it. After `until` they may leave."""
        return (
            bool(name)
            and self._known
            and not self.ambiguous(name)
            and all(used[name] == 1 for at, used in self._lists if until is None or at <= until)
        )


def _member_names(session: Session, club: Club) -> list[str]:
    """The names in EA's latest member list."""
    latest = (
        select(PlayerStatSnapshot.raw)
        .where(
            PlayerStatSnapshot.club_id == club.id,
            PlayerStatSnapshot.source_endpoint == "members/stats",
        )
        .order_by(PlayerStatSnapshot.observed_at.desc(), PlayerStatSnapshot.id.desc())
    )
    roster = session.scalars(latest.limit(1)).first()
    return [member["name"] for member in roster["members"]] if roster else []
