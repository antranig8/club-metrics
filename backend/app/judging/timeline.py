"""Line up EA's season counters with stored league matches.

A reading of the counters says how many matches it includes but not which ones. EA may also
update its counters after its match list, and matches can be missing from the archive. Where
the two cannot be aligned with confidence, the timeline is cut and nothing is inferred
across the cut.
"""

from bisect import bisect_left, bisect_right
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from itertools import pairwise

from app.judging.progression import BOTTOM_DIVISION, Chain, Counters

# Assumed to be long enough for EA's counters to catch up with a finished match.
SETTLING_TIME = timedelta(hours=1)


@dataclass(frozen=True)
class LeagueMatch:
    id: int
    played_at: datetime
    result: str | None


@dataclass(frozen=True)
class Reading:
    """Season counters, unchanged from their first observation until last_observed_at."""

    snapshot_id: int
    last_observed_at: datetime
    record: tuple[int, int, int]  # Wins, draws, losses.
    counters: Counters

    @property
    def games(self) -> int:
        return sum(self.record)


@dataclass
class _Placed:
    reading: Reading
    position: int
    # False when a match may be missing between this reading and that side.
    joins_earlier: bool = True
    joins_later: bool = True


@dataclass
class Segment:
    """Consecutive matches and the evidence around them."""

    matches: Sequence[LeagueMatch]
    chain: Chain
    snapshots: dict[int, int] = field(default_factory=dict)  # Position to snapshot ID.


def build_segments(
    matches: Sequence[LeagueMatch],
    readings: Iterable[Reading],
    *,
    gaps: Iterable[tuple[datetime, datetime]] = (),
    phases_by_match: dict[int, str] | None = None,
    phases_by_time: Iterable[tuple[datetime, str]] = (),
) -> list[Segment]:
    """`matches` and `readings` are in chronological order. `gaps` may hide missing matches."""
    times = [match.played_at for match in matches]
    placed, cuts = _place(matches, times, list(readings))
    # Equal timestamps have no reliable order, even if insertion IDs differ.
    ties = {(a, b) for a, b in pairwise(times) if a == b}
    for after, before in [*gaps, *ties]:
        low, high = sorted((bisect_right(times, after), bisect_left(times, before)))
        cut = range(low, high + 1)
        cuts.update(cut)
        for item in placed:
            if item.position in cut:
                item.joins_earlier = item.joins_later = False

    observed: dict[int, str] = {}
    for time, phase in phases_by_time:
        position = bisect_right(times, time)
        if (
            position < len(matches)
            and position not in cuts
            and (not position or time != times[position - 1])
        ):
            observed[position] = phase
    explicit = phases_by_match or {}

    edges = sorted({0, len(matches), *cuts})
    segments = []
    for start, end in pairwise(edges):
        part = matches[start:end]
        segment = Segment(part, Chain([match.result for match in part]))
        for item in placed:
            inside = start < item.position < end
            at_start = item.position == start and item.joins_later
            at_end = item.position == end and item.joins_earlier
            if inside or at_start or at_end:
                segment.chain.counters[item.position - start] = item.reading.counters
                segment.snapshots[item.position - start] = item.reading.snapshot_id
        segment.chain.observed_phases = {
            position - start: phase
            for position, phase in observed.items()
            if start <= position <= end
        } | {index: explicit[match.id] for index, match in enumerate(part) if match.id in explicit}
        if start == 0 and placed and placed[0].joins_earlier:
            segment.chain.season_start = _covers_whole_season(part, placed[0])
        segments.append(segment)
    return segments


def _covers_whole_season(matches: Sequence[LeagueMatch], first: _Placed) -> bool:
    counters = first.reading.counters
    return (
        # Holds when the club started the season in the bottom division.
        counters.division + counters.promotions - counters.relegations == BOTTOM_DIVISION
        and (first.position > 0 or first.joins_later)
        and first.reading.games == first.position
        and _record(matches[: first.position]) == first.reading.record
    )


def _place(
    matches: Sequence[LeagueMatch], times: list[datetime], readings: list[Reading]
) -> tuple[list[_Placed], set[int]]:
    """Position each reading after the matches it includes. Only readings that stayed the
    same well after the last match are trusted to be up to date. They anchor the others."""
    placed: list[_Placed] = []
    cuts: set[int] = set()
    waiting: list[Reading] = []
    anchor: _Placed | None = None

    def cut(earlier: _Placed, position: int) -> None:
        earlier.joins_later = False
        cuts.update(range(earlier.position, position + 1))

    for reading in readings:
        count = bisect_right(times, reading.last_observed_at)
        settled = (
            reading.last_observed_at - times[count - 1] >= SETTLING_TIME
            if count
            else reading.games == 0
        )
        if not settled:
            waiting.append(reading)
            continue
        if reading.games == 0 and count:
            # A new season: these counters include none of the stored matches.
            following = _Placed(reading, count, joins_earlier=False)
            cuts.add(count)
        else:
            following = _Placed(reading, count)
        offset = reading.games - count
        start = anchor.position if anchor else 0
        if anchor is None:
            # Nothing earlier vouches for these matches unless they are the whole season.
            continuous = offset == 0 and _record(matches[:count]) == reading.record
        else:
            continuous = anchor.reading.games - anchor.position == offset
        between = _between(waiting, offset, start, count, times) if continuous else []
        if not continuous:
            following.joins_earlier = False
            if anchor:
                cut(anchor, count)
            else:
                cuts.update(range(count + 1))
        placed += [*between, following]
        waiting, anchor = [], following

    # A match missing after the last anchor would go unnoticed, so newer matches stay
    # separate until the counters confirm them.
    if anchor is None:
        cuts.update(range(len(matches) + 1))
    elif anchor.position < len(matches):
        cut(anchor, len(matches))

    for earlier, later in pairwise(placed):
        between = matches[earlier.position : later.position]
        gained = tuple(
            b - a for a, b in zip(earlier.reading.record, later.reading.record, strict=True)
        )
        if earlier.joins_later and later.joins_earlier and _record(between) != gained:
            cut(earlier, later.position)
            later.joins_earlier = False

    # Readings at the same position share its missing neighbors.
    for earlier, later in pairwise(placed):
        if earlier.position == later.position and not earlier.joins_earlier:
            later.joins_earlier = False
    for later, earlier in pairwise(reversed(placed)):
        if earlier.position == later.position and not later.joins_later:
            earlier.joins_later = False
    return placed, cuts


def _between(
    waiting: list[Reading], offset: int, low: int, high: int, times: list[datetime]
) -> list[_Placed]:
    placed = []
    for reading in waiting:
        position = reading.games - offset
        # A delayed response may describe an earlier game, never a future one.
        if not low <= position <= min(high, bisect_right(times, reading.last_observed_at)):
            continue
        placed.append(_Placed(reading, position))
        low = position
    return placed


def _record(matches: Sequence[LeagueMatch]) -> tuple[int, int, int]:
    results = [match.result for match in matches]
    return results.count("win"), results.count("draw"), results.count("loss")
