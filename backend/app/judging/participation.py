"""What a player's row can support: did they play, for how long, and are the numbers real?"""

from dataclasses import dataclass, field
from typing import Any

from app.ea.events import corroborated_statistics, parse_events
from app.ea.parsing import player_statistics, to_count

# EA's named pass count often differs from its own events by one or two.
PASS_TOLERANCE = 2


@dataclass(frozen=True)
class Participation:
    status: str  # played, not_played or unknown
    clock_share: float | None  # Of the longest time any player spent in the match.
    # reconciled   named statistics agree with EA's events
    # withheld     every named count is zero although events show activity
    # conflicting  the two sources disagree
    # unchecked    no informative comparison or a missing named value
    # none         the player did not play, so zeros describe no performance
    statistics: str
    # EA's userResult was nonzero. In research this marked early departures. Inferred.
    left_early: bool | None
    comparisons: dict[str, str] = field(default_factory=dict)


def match_clock(raw_match: dict[str, Any]) -> int | None:
    """Longest reported playing time in either squad, as the length of the match."""
    squads = raw_match.get("players")
    if not isinstance(squads, dict):
        return None
    seconds = [
        to_count(player.get("secondsPlayed"))
        for squad in squads.values()
        if isinstance(squad, dict)
        for player in squad.values()
        if isinstance(player, dict)
    ]
    return max((value for value in seconds if value is not None), default=None)


def human_players(raw_match: dict[str, Any], club_id: str | None) -> int | None:
    """People who actually played for a club. EA fills the other places with AI players."""
    squads = raw_match.get("players")
    squad = squads.get(club_id) if isinstance(squads, dict) else None
    if not isinstance(squad, dict) or not squad:
        return None
    count = 0
    for player in squad.values():
        seconds = to_count(player.get("secondsPlayed")) if isinstance(player, dict) else None
        if seconds is None:
            return None
        count += seconds > 0
    return count


def assess(raw: dict[str, Any], clock: int | None) -> Participation:
    named = player_statistics(raw)
    seconds = named["seconds_played"]
    user_result = to_count(raw.get("userResult"))
    left_early = None if user_result is None else user_result != 0
    if seconds is None:
        return Participation("unknown", None, "unchecked", None)
    if seconds == 0:
        return Participation("not_played", 0.0, "none", None)
    share = round(seconds / clock, 4) if clock else None
    status, comparisons = _compare_sources(raw, named)
    return Participation("played", share, status, left_early, comparisons)


def _compare_sources(raw: dict[str, Any], named: dict[str, Any]) -> tuple[str, dict[str, str]]:
    events = parse_events(raw)
    if not events:
        return "unchecked", {}
    counted = corroborated_statistics(events)
    checks = {}
    for column, value in counted.items():
        if named[column] is None:
            checks[column] = "unchecked"
        elif named[column] == value:
            checks[column] = "exact" if value else "both_zero"
        elif column == "passes_completed" and abs(named[column] - value) <= PASS_TOLERANCE:
            checks[column] = "within_tolerance"
        else:
            checks[column] = "conflicting"
    counts = ("goals", "assists", "shots", "passes_attempted", "passes_completed")
    counts += ("tackles_attempted", "tackles_completed", "saves")
    if any(counted.values()) and all(named[column] == 0 for column in counts):
        return "withheld", checks
    if "conflicting" in checks.values():
        return "conflicting", checks
    if "unchecked" in checks.values() or set(checks.values()) == {"both_zero"}:
        return "unchecked", checks
    return "reconciled", checks
