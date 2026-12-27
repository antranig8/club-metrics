"""What a player's row can support: did they play, for how long, and are the numbers real?"""

from dataclasses import dataclass, field
from typing import Any

from app.ea.events import parse_events
from app.ea.parsing import player_statistics, to_count
from app.judging.statistics import CATALOGUE, VERIFIED, total


@dataclass(frozen=True)
class Participation:
    # played       EA recorded playing time
    # unrecorded   EA recorded zero seconds. The pilot showed that the person may have played.
    # unknown      no usable playing time
    status: str
    clock_share: float | None  # Of the longest time any player spent in the match.
    # reconciled   within the diagnostic tolerance, not necessarily exact
    # withheld     every named count is zero although events show activity
    # inflated     positive discrepancies including completed passes. Cause unknown.
    # conflicting  the two sources disagree in some other way
    # unchecked    no informative comparison or a missing named value
    # none         no playing time was recorded, so zeros describe no performance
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
    """People with recorded playing time. EA fills the other places with AI players. A row with
    zero seconds may still have taken part, so this can be too low."""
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
        return Participation("unknown", None, "unchecked", left_early)
    if seconds == 0:
        return Participation("unrecorded", None, "none", left_early)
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
    if not any(named[column] for column in counts):
        if active and all(named[column] == 0 for column in counts):
            return "withheld", checks
        return "unchecked", checks
    if surplus:
        # A diagnostic pattern only. Neither source identifies who controlled the action.
        inflated = min(surplus.values()) > 0 and "passes_completed" in surplus
        return "inflated" if inflated else "conflicting", checks
    if "unchecked" in checks.values() or set(checks.values()) == {"both_zero"}:
        return "unchecked", checks
    return "reconciled", checks


def measure(raw: dict[str, Any], participation: Participation) -> dict[str, dict[str, Any]]:
    """Every catalogued statistic of an appearance, with both sources.

    A value records exact internal agreement only. It cannot establish individual credit.
    """
    if participation.status != "played":
        return {}
    events = parse_events(raw)
    measured = {}
    for statistic in CATALOGUE:
        named = to_count(raw.get(statistic.named)) if statistic.named else None
        counted = total(events, statistic.codes) if events and statistic.codes else None
        value = None
        if (
            statistic.status == VERIFIED
            and named is not None
            and named == counted
            and participation.statistics != "withheld"
            and (named or "exact" in participation.comparisons.values())
        ):
            value = named
        measured[statistic.name] = {
            "value": value,
            "status": statistic.status,
            "named": named,
            "events": counted,
        }
    # Even an exact pair may be inconsistent with another count from the same source.
    for part, whole in (("goals", "shots"), ("passes_completed", "passes_attempted")):
        for source in ("named", "events"):
            low, high = measured[part][source], measured[whole][source]
            if low is not None and high is not None and low > high:
                measured[part]["value"] = measured[whole]["value"] = None
    return measured
