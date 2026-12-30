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
from itertools import dropwhile, groupby, pairwise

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
    last_as: dict[str, datetime] = field(default_factory=dict)  # Their last match under each.
    replaced_as: dict[str, datetime] = field(default_factory=dict)  # The same, before corrections.

    def last_use(self, name: str) -> datetime:
        """The last match that ever named them so, even if it was corrected since."""
        found = [uses[name] for uses in (self.last_as, self.replaced_as) if name in uses]
        return max(found, default=self.first_match)

    def names_since(self, name: str) -> set[str]:
        """What they were called after `name`, if it is no longer theirs."""
        gone, current = self.last_use(name), same(self.name or "")
        later = {other for other in self.names if self.last_use(other) >= gone}
        return set() if current == name else (later | {current}) - {name, ""}


@dataclass
class _MemberList:
    """The names EA listed, and when they were first and last seen like this. Both are times of
    actual observations. What the list was before, after or between two of them is unknown."""

    names: list[str]
    first: datetime
    last: datetime
    used: Counter[str] = field(init=False)

    def __post_init__(self) -> None:
        self.used = Counter(map(same, self.names))


class People:
    """Everyone with a stored match for this club, and the latest member list."""

    def __init__(
        self, session: Session, club: Club, withdrawn: Iterable[str], informed_at: datetime | None
    ) -> None:
        self._people: dict[str, _Person] = {}
        used_name = PlayerMatchStats.raw["playername"].astext
        rows = session.execute(
            select(
                Player.ea_player_id,
                Player.gamertag,
                used_name,
                func.min(Match.played_at),
                func.max(Match.played_at),
            )
            .join(PlayerMatchStats, PlayerMatchStats.player_id == Player.id)
            .join(ClubMatch, ClubMatch.id == PlayerMatchStats.club_match_id)
            .join(Match, Match.id == ClubMatch.match_id)
            .where(ClubMatch.club_id == club.id)
            .group_by(Player.ea_player_id, Player.gamertag, used_name)
        )
        used_at: list[tuple[str, str, datetime]] = []
        for ea_id, latest, used, first, last in rows:
            person = self._people.setdefault(ea_id, _Person(latest, first))
            person.first_match = min(person.first_match, first)
            person.names |= {same(name) for name in (latest, used) if name}
            used_at.append((ea_id, same(used or ""), first))
            person.last_as[same(used or "")] = max(last, person.last_as.get(same(used or ""), last))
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
                    person = self._people[ea_id]
                    person.names.add(same(name))
                    replaced = person.replaced_as.get(same(name), played_at)
                    person.replaced_as[same(name)] = max(played_at, replaced)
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
        self._lists = _member_lists(session, club)
        self._roster = self._lists[-1].names if self._lists else []
        self._notice = None
        if informed_at is not None:
            self._notice = _Notice(self._lists, informed_at)
            self.hidden |= {
                ea_id
                for ea_id, person in self._people.items()
                if person.first_match > informed_at and not self._entered_told(ea_id, person)
            }
        # A name someone hidden ever used stays off the list, even if others use it as well.
        self._withheld = listed | {n for ea_id in self.hidden for n in self._people[ea_id].names}
        self._listed_ids = {ea_id for _, ea_id in self.squad()}

    @property
    def has_roster(self) -> bool:
        return bool(self._roster)

    def current_member(self, ea_id: str) -> bool | None:
        """Whether the latest member list has them, by the same decision that links its names.
        Unknown if their name may mean somebody else, or if it is missing from a list that was
        last seen before they played."""
        if ea_id in self._listed_ids:
            return True
        person = self._people[ea_id]
        name = same(person.name or "")
        if not self._lists or not self._means(name, ea_id) or self._lists[-1].used[name]:
            return None
        return False if self._lists[-1].last > max(person.last_as.values()) else None

    def _means(self, name: str, ea_id: str) -> bool:
        """Whether `name` can only be this person, on the latest list or gone from it."""
        return self._owners[name] == {ea_id} and self._still_theirs(name, ea_id)

    def _still_theirs(self, name: str, ea_id: str) -> bool:
        """Whether this is their name and no member list since their last match puts it in doubt."""
        person = self._people[ea_id]
        is_current = same(person.name or "") == name and name in person.last_as
        return is_current and not self._doubted(name, ea_id)

    def _doubted(self, name: str, ea_id: str) -> bool:
        """Whether two members shared this name, or it left the list and returned, since this person
        last played under it. Who returned, or who of the two stayed, is unknown until they play."""
        person = self._people[ea_id]
        played = person.last_as.get(name, person.first_match)
        # A list seen on both sides of that match counts on both.
        before = [seen.used[name] for seen in self._lists if seen.first <= played]
        since = [seen.used[name] for seen in self._lists if seen.last > played]
        if max(before[-1:] + since, default=0) > 1:
            return True
        if not any(before):  # The list may take a while to show a name for the first time.
            since = list(dropwhile(lambda times: times == 0, since))
        return any(times == 0 and later for times, later in pairwise(since))

    def squad(self) -> list[tuple[str, str | None]]:
        """The latest member list as (name, ID). An ID only where the name can mean nobody else."""
        members = []
        for name in self._roster:
            key = same(name)
            owners = self._owners.get(key, set())
            if key in self._withheld or not self._was_told(key, owners):
                continue
            members.append((name, next((o for o in owners if self._means(key, o)), None)))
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
            if used[name] <= (1 if is_current else 0) and not self._doubted(name, ea_id):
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
        # Once whoever had it last was listed next to it under a later name, it is somebody else's.
        # That also holds if another one had it in the same match and has not played since.
        holders = self._last_holders(key, owners)
        if any(self._notice.apart(key, person.names_since(key)) for person in holders):
            return False
        if any(self._still_theirs(key, ea_id) for ea_id in owners):
            return True
        # Nobody is known to be meant, so the name itself must have been told.
        return self._notice.covers(key)

    def _last_holders(self, name: str, owners: set[str]) -> list[_Person]:
        """Whoever played under this name last. All of them if that cannot be told: they did so in
        the same match, or a match named one of them so before it was corrected."""
        people = [self._people[ea_id] for ea_id in owners]
        last = max((p.last_as[name] for p in people if name in p.last_as), default=None)
        return [p for p in people if last is None or p.last_use(name) >= last]


class _Notice:
    """The member list that was told about the archive, and every list since."""

    def __init__(self, lists: list[_MemberList], informed_at: datetime) -> None:
        older = sum(seen.first <= informed_at for seen in lists)
        # Without a list as old as the notice, no name can be shown to have been told.
        self._known = older > 0
        self._lists = lists[max(older - 1, 0) :]

    def ambiguous(self, name: str) -> bool:
        """Whether two members shared this name at the notice or later."""
        return any(seen.used[name] > 1 for seen in self._lists)

    def apart(self, name: str, others: set[str]) -> bool:
        """Whether a list had this name and one of the others, at the notice or later. They were two
        members then, and stay so when one of them leaves the list."""
        return any(seen.used[name] and any(seen.used[o] for o in others) for seen in self._lists)

    def covers(self, name: str, until: datetime | None = None) -> bool:
        """Whether this name was told and has meant the same one member since. After a gap in the
        lists somebody else may have it. After `until` they may leave."""
        return (
            bool(name)
            and self._known
            and not self.ambiguous(name)
            and all(s.used[name] == 1 for s in self._lists if until is None or s.first <= until)
        )


def _member_lists(session: Session, club: Club) -> list[_MemberList]:
    """The names in EA's member lists, oldest first, each time they changed. The totals next to
    them change with every match and are not read, so several stored rows can be one list."""
    names = func.jsonb_path_query_array(
        PlayerStatSnapshot.raw, cast("$.members[*].name", JSONPATH), type_=JSONB
    )
    rows = session.execute(
        select(names, PlayerStatSnapshot.observed_at, PlayerStatSnapshot.last_observed_at)
        .where(
            PlayerStatSnapshot.club_id == club.id,
            PlayerStatSnapshot.source_endpoint == "members/stats",
        )
        .order_by(PlayerStatSnapshot.observed_at, PlayerStatSnapshot.id)
    )
    unchanged = (list(group) for _, group in groupby(rows, lambda row: row[0]))
    return [_MemberList(group[0][0], group[0][1], group[-1][2]) for group in unchanged]
