"""What a player's row can support: did they play, for how long, and are the numbers real?"""

from dataclasses import dataclass
from typing import Any

from app.ea.events import corroborated_statistics, parse_events
from app.ea.parsing import player_statistics

# EA's named pass count often differs from its own events by one or two.
PASS_TOLERANCE = 2


@dataclass(frozen=True)
class Participation:
    status: str  # played, not_played or unknown
    clock_share: float | None  # Of the longest time any player spent in the match.
    # reconciled   named statistics agree with EA's events
    # withheld     every named count is zero although events show activity
    # conflicting  the two sources disagree
    # unchecked    no readable events
    # none         the player did not play, so zeros describe no performance
    statistics: str
    # EA's userResult was nonzero. In research this marked early departures. Inferred.
    left_early: bool | None


def match_clock(raw_match: dict[str, Any]) -> int | None:
    """Longest reported playing time in either squad, as the length of the match."""
    seconds = [
        player_statistics(player)["seconds_played"]
        for squad in (raw_match.get("players") or {}).values()
        if isinstance(squad, dict)
        for player in squad.values()
        if isinstance(player, dict)
    ]
    return max((value for value in seconds if value is not None), default=None)


def human_players(raw_match: dict[str, Any], club_id: str | None) -> int | None:
    """People who actually played for a club. EA fills the other places with AI players."""
    squad = (raw_match.get("players") or {}).get(club_id)
    if not isinstance(squad, dict):
        return None
    return sum(
        isinstance(player, dict) and bool(player_statistics(player)["seconds_played"])
        for player in squad.values()
    )


def assess(raw: dict[str, Any], clock: int | None) -> Participation:
    named = player_statistics(raw)
    seconds = named["seconds_played"]
    user_result = raw.get("userResult")
    left_early = None if user_result is None else str(user_result) != "0"
    if seconds is None:
        return Participation("unknown", None, "unchecked", left_early)
    if seconds == 0:
        return Participation("not_played", 0.0, "none", left_early)
    share = round(seconds / clock, 4) if clock else None
    return Participation("played", share, _compare_sources(raw, named), left_early)


def _compare_sources(raw: dict[str, Any], named: dict[str, Any]) -> str:
    events = parse_events(raw)
    if not events:
        return "unchecked"
    counted = corroborated_statistics(events)
    counts = ("goals", "assists", "shots", "passes_attempted", "passes_completed")
    counts += ("tackles_attempted", "tackles_completed", "saves")
    if any(counted.values()) and all(named[column] == 0 for column in counts):
        return "withheld"
    for column, value in counted.items():
        tolerance = PASS_TOLERANCE if column == "passes_completed" else 0
        if named[column] is None or abs(named[column] - value) > tolerance:
            return "conflicting"
    return "reconciled"
