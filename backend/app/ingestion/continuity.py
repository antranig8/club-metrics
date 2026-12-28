"""Signs that matches were played and never stored. None of them can prove completeness."""

from bisect import bisect_right
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta

from app.judging.timeline import SETTLING_TIME


@dataclass(frozen=True)
class Shortfall:
    """EA's season counter grew by `missing` more games than were stored in between."""

    after: datetime
    before: datetime
    missing: int


def league_shortfalls(
    played_at: Sequence[datetime], readings: Iterable[tuple[datetime, int]]
) -> list[Shortfall]:
    """Compare the season's game counter with the stored league matches.

    `played_at` is sorted. Use both the first and last confirmations of each snapshot in order.
    Reconfirming an old loss should not continually reset its alert date.
    Only readings taken well after the latest stored match count, because EA updates
    the counter late. Within a season the counter should exceed the stored matches by a
    constant: those played before collection began. If that excess grows, matches are missing.
    """
    found = []
    excess = since = games = None
    for seen_at, value in readings:
        if games is not None and value < games:
            excess = None  # A new season restarts the counter.
        games = value
        count = bisect_right(played_at, seen_at)
        if count and seen_at - played_at[count - 1] < SETTLING_TIME:
            continue
        if excess is not None and value - count < excess:
            continue  # The counter lags. Its later recovery must not look like a loss.
        if excess is not None and value - count > excess:
            found.append(Shortfall(since, seen_at, value - count - excess))
        excess, since = value - count, seen_at
    return found


def interruptions(
    synced_at: Sequence[datetime], now: datetime, longest: timedelta
) -> list[tuple[datetime, datetime]]:
    """Periods without a successful sync that lasted longer than `longest`, oldest first."""
    ends = [*synced_at[1:], now] if synced_at else []
    return [(a, b) for a, b in zip(synced_at, ends, strict=True) if b - a > longest]
