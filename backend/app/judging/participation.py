"""What a player's row can support: did they play, for how long, and are the numbers real?"""

from dataclasses import dataclass, field
from typing import Any

from app.ea.events import parse_events
from app.ea.parsing import player_statistics, to_count
from app.judging.statistics import CATALOGUE, VERIFIED, total


@dataclass(frozen=True)
class Participation:
    status: str  # played, not_played or unknown
    clock_share: float | None  # Of the longest time any player spent in the match.
    # reconciled   named statistics agree with EA's events
    # withheld     every named count is zero although events show activity
    # inflated     named totals exceed the player's own events, and passes clearly do. EA seems
    #              to add the AI teammates' numbers to one person per side. Inferred.
    # conflicting  the two sources disagree in some other way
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
    checks, surplus, active = {}, {}, False
    for statistic in CATALOGUE:
        if statistic.status != VERIFIED or not statistic.codes:
            continue
        value, counted = to_count(raw.get(statistic.named)), total(events, statistic.codes)
        active = active or counted > 0
        if value is None:
            checks[statistic.name] = "unchecked"
            continue
        if value == counted:
            checks[statistic.name] = "exact" if counted else "both_zero"
        elif abs(value - counted) <= statistic.tolerance:
            checks[statistic.name] = "within_tolerance"
        else:
            checks[statistic.name] = "conflicting"
            surplus[statistic.name] = value - counted
    counts = ("goals", "assists", "shots", "passes_attempted", "passes_completed")
    counts += ("tackles_attempted", "tackles_completed", "saves")
    if active and all(named[column] == 0 for column in counts):
        return "withheld", checks
    if surplus:
        # AI teammates always pass, so a surplus without passes needs another explanation.
        inflated = min(surplus.values()) > 0 and "passes_completed" in surplus
        return "inflated" if inflated else "conflicting", checks
    if "unchecked" in checks.values() or set(checks.values()) == {"both_zero"}:
        return "unchecked", checks
    return "reconciled", checks


def measure(raw: dict[str, Any], participation: Participation) -> dict[str, dict[str, Any]]:
    """Every catalogued statistic of an appearance, with both sources.

    `value` is what judging may use. It stays null unless the meaning is verified and nothing
    in this row disputes the number. Neither source ever stands in for the other.
    """
    if participation.status != "played":
        return {}
    events = parse_events(raw)
    measured = {}
    for statistic in CATALOGUE:
        named = to_count(raw.get(statistic.named)) if statistic.named else None
        counted = total(events, statistic.codes) if events and statistic.codes else None
        value = None
        if statistic.status == VERIFIED and participation.statistics != "withheld":
            if statistic.named and statistic.codes:
                if None not in (named, counted) and abs(named - counted) <= statistic.tolerance:
                    value = named
            elif statistic.named:
                # Nothing can check this field directly, so the rest of the row must be sound.
                value = named if participation.statistics == "reconciled" else None
            else:
                value = counted
        measured[statistic.name] = {
            "value": value,
            "status": statistic.status,
            "named": named,
            "events": counted,
        }
    return measured
