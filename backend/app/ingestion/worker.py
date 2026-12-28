"""The long-running polling loop."""

import logging
import threading
import time
from collections.abc import Callable

import httpx

from app.ingestion.collector import Collector, CycleResult, next_delay

log = logging.getLogger(__name__)


def wait_for_stop(stop: threading.Event, seconds: float) -> bool:
    """Sleep, returning True as soon as `stop` is set.

    Short waits, because Windows only delivers signals such as Ctrl+C between them.
    """
    deadline = time.monotonic() + seconds
    while not stop.is_set() and (remaining := deadline - time.monotonic()) > 0:
        stop.wait(min(remaining, 1.0))
    return stop.is_set()


def unattended_cycle(
    collector: Collector,
    heartbeat_url: str | None,
    *,
    transport: httpx.BaseTransport | None = None,
) -> CycleResult:
    """One cycle nobody is watching. An outside monitor notices when the heartbeats stop,
    which also covers a scheduler that never starts us. Nothing but the request is sent."""
    result = collector.run(unattended=True)
    if result.matches_synced and heartbeat_url:
        try:
            with httpx.Client(transport=transport, timeout=10) as http:
                http.get(heartbeat_url).raise_for_status()
        except httpx.HTTPError as exc:
            # The type only: the address is a secret.
            log.warning("heartbeat failed: %s", type(exc).__name__)
    return result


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
