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
    follow_up: Callable[[], object] | None = None,
    job_heartbeat_url: str | None = None,
    transport: httpx.BaseTransport | None = None,
) -> CycleResult:
    """One cycle nobody is watching. An outside monitor notices when the heartbeats stop,
    which also covers a scheduler that never starts us. Nothing but the request is sent.

    The first heartbeat says that matches were synced, which is urgent. The second says that the
    whole job succeeded, `follow_up` included. `follow_up` also runs after a partial cycle,
    because the matches that did arrive still need it.
    """
    result = collector.run(unattended=True)
    if result.matches_synced:
        beat(heartbeat_url, transport)
    if follow_up and result.status in ("success", "partial"):
        try:
            follow_up()
        except Exception as exc:
            # The type only: database errors can quote row contents.
            log.error("the step after collection failed: %s", type(exc).__name__)
            result.follow_up_failed = True
    if result.status == "success" and not result.follow_up_failed:
        beat(job_heartbeat_url, transport)
    return result


def beat(url: str | None, transport: httpx.BaseTransport | None = None) -> None:
    """Tell an outside monitor that something worked. A failing monitor changes nothing."""
    if not url:
        return
    try:
        with httpx.Client(transport=transport, timeout=10) as http:
            http.get(url).raise_for_status()
    except httpx.HTTPError as exc:
        # The type only: the address is a secret.
        log.warning("heartbeat failed: %s", type(exc).__name__)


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
