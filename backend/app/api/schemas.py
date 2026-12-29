"""Everything the application may say. A field that is not listed here cannot leave the server."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class _View(BaseModel):
    model_config = ConfigDict(extra="forbid")


class SignIn(_View):
    key: str = Field(max_length=100)


class Session(_View):
    """Who is asking. The role is null until they sign in."""

    login: bool  # Whether the application itself asks for a key.
    name: str | None
    role: Literal["owner", "member", "visitor"] | None  # Nobody signs in to a public site.
    individuals: bool  # Whether single matches and players may be opened.
    synthetic: bool


class Conclusion(_View):
    """Null means it could not be established. `certainty` says why."""

    value: str | None
    certainty: Literal["verified", "inferred", "ambiguous", "unavailable"]


class Record(_View):
    """Results of the stored matches only, never of everything that was played."""

    category: str
    matches: int
    first: datetime
    last: datetime
    wins: int
    draws: int
    losses: int
    unknown: int
    goals_for: int
    goals_against: int
    matches_with_score: int
    clean_sheets: int  # Among the matches with a score.


class SeasonCounter(_View):
    """EA's own count of this season's league matches. It covers matches we never stored."""

    games: int
    wins: int | None
    draws: int | None
    losses: int | None
    last_confirmed: datetime


class Period(_View):
    start: datetime
    end: datetime


class Shortfall(Period):
    missing: int


class Gap(Period):
    category: str


class Coverage(_View):
    last_sync: datetime | None
    first_sync: datetime | None
    up_to_date: bool
    waiting_until: datetime | None
    attention: list[str]
    window_gaps: list[Gap]
    league_shortfalls: list[Shortfall]
    interruptions: list[Period]
    rejected_matches: int


class EvidenceCounts(_View):
    """How many of our appearances have which kind of evidence. `withdrawn` counts everyone who
    may not be shown, which includes people who have not been told yet."""

    states: dict[str, int]
    held: int
    withdrawn: int


class Overview(_View):
    club: str
    coverage: Coverage
    records: list[Record]
    season: SeasonCounter | None
    evidence: EvidenceCounts


class MatchSummary(_View):
    id: str
    played_at: datetime
    opponent: str | None
    goals_for: int | None
    goals_against: int | None
    result: str | None
    result_from_score: bool  # EA set no result, so it follows from the goals.
    category: Conclusion
    completion: Conclusion
    phase: Conclusion
    corrections: int
    people: int | None
    evidence: EvidenceCounts


class MatchPage(_View):
    """`records` covers the whole selection, `first` and `last` the whole archive."""

    total: int
    offset: int
    first: datetime | None
    last: datetime | None
    records: list[Record]
    matches: list[MatchSummary]


class Statistic(_View):
    """`value` is set only where EA's two sources agree. That never proves who did it."""

    name: str
    # agreed       both sources give the same count
    # disputed     they differ, or contradict another count
    # one_source   nothing to compare with
    # missing      neither source has a usable count
    state: Literal["agreed", "disputed", "one_source", "missing"]
    value: int | None
    named: int | None
    events: int | None
    attribution: Literal["unverified"] = "unverified"


class Appearance(_View):
    """While `held`, only the name is known. The rest stays on the server."""

    player_id: str
    player: str
    held: bool
    evidence: str | None = None
    position: str | None = None
    recorded_seconds: int | None = None
    possible_early_exit: bool | None = None
    ea_rating: float | None = None
    ea_man_of_the_match: bool | None = None
    statistics: list[Statistic] = []


class MatchDetail(_View):
    club: str
    match: MatchSummary
    corrected_at: list[datetime]
    technical_pilot: bool
    shows_rating: bool  # False while the owner has not approved showing EA's opinion.
    appearances: list[Appearance]


class PlayerSummary(_View):
    id: str
    name: str
    appearances: int
    first: datetime
    last: datetime
    # Null whenever the member list cannot tell. Matched by name, so only a hint.
    current_member: bool | None
    shirt: int | None  # From the squad, not from EA.


class SquadMember(_View):
    name: str
    # Null until a match of theirs is stored, and whenever the name could mean someone else.
    id: str | None
    shirt: int | None  # From the squad, not from EA. Null without an ID.


class Squad(_View):
    """EA's member list without those who may not be shown. Its order says nothing about merit."""

    members: list[SquadMember]
    some_placed_last: bool  # Alphabetical apart from a few the owner placed at the end.


class PlayerAppearance(_View):
    match_id: str
    played_at: datetime
    opponent: str | None
    goals_for: int | None
    goals_against: int | None
    appearance: Appearance


class PlayerProfile(_View):
    """Counts describe evidence and opportunity. They are not a measure of quality."""

    player: PlayerSummary
    positions: dict[str, int]
    recorded_seconds: int | None
    shows_rating: bool
    evidence: EvidenceCounts
    offset: int
    appearances: list[PlayerAppearance]


class Definition(_View):
    name: str
    area: str
    status: str
    sources: int
    shown: bool
    overlaps_with: list[str]


class Catalogue(_View):
    fingerprint: str
    statistics: list[Definition]
