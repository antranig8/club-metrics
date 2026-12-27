"""The long-running polling loop."""

import logging
import threading
import time
from collections.abc import Callable

from app.ingestion.collector import CycleResult

log = logging.getLogger(__name__)

MAX_BACKOFF_SECONDS = 3600


def next_delay(poll_interval: int, result: CycleResult | None, blocked_streak: int) -> float:
    """Normally the poll interval; doubled for each consecutive cycle in which EA blocked us."""
    delay = float(poll_interval)
    if blocked_streak:
        # Bound the exponent too: an indefinitely blocked worker must never overflow.
        cap = max(MAX_BACKOFF_SECONDS, poll_interval)
        delay = min(poll_interval * 2 ** min(blocked_streak, cap.bit_length()), cap)
    if result is not None and result.retry_after:
        delay = max(delay, result.retry_after)
    return delay


def wait_for_stop(stop: threading.Event, seconds: float) -> bool:
    """Sleep, returning True as soon as `stop` is set.

    Short waits, because Windows only delivers signals such as Ctrl+C between them.
    """
    deadline = time.monotonic() + seconds
    while not stop.is_set() and (remaining := deadline - time.monotonic()) > 0:
        stop.wait(min(remaining, 1.0))
    return stop.is_set()


def run_worker(
    collect: Callable[[], CycleResult], poll_interval: int, wait: Callable[[float], bool]
) -> None:
    """Collect until `wait` returns True. No failure of a single cycle ends the loop."""
    blocked_streak = 0
    while True:
        result = None
        try:
            result = collect()
        except Exception:
            log.exception("collection cycle failed; trying again next interval")
        blocked_streak = blocked_streak + 1 if result is not None and result.blocked else 0
        delay = next_delay(poll_interval, result, blocked_streak)
        if blocked_streak:
            log.error("EA is refusing requests; next attempt in %.0fs", delay)
        if wait(delay):
            log.info("worker stopped")
            return
