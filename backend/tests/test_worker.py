import signal
import threading
import time

import pytest
from app.config import Settings
from app.ingestion.collector import CycleResult
from app.ingestion.worker import next_delay, run_worker, wait_for_stop


def test_worker_survives_failures_and_slows_down_when_blocked():
    blocked = CycleResult(blocked=True)
    pending = [CycleResult(), RuntimeError("database down"), blocked, blocked, CycleResult()]
    waits = []

    def collect():
        outcome = pending.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome

    def wait(seconds):
        waits.append(seconds)
        return not pending

    run_worker(collect, 300, wait)
    assert waits == [300, 300, 600, 1200, 300]


def test_stop_signal_interrupts_the_wait():
    stop = threading.Event()
    previous = signal.signal(signal.SIGTERM, lambda *_: stop.set())
    timer = threading.Timer(0.2, signal.raise_signal, [signal.SIGTERM])
    try:
        started = time.monotonic()
        timer.start()
        assert wait_for_stop(stop, 60)
        assert time.monotonic() - started < 5
    finally:
        signal.signal(signal.SIGTERM, previous)
    assert not wait_for_stop(threading.Event(), 0.01)


def test_backoff_is_capped_and_retry_after_wins():
    assert next_delay(300, CycleResult(blocked=True), 20) == 3600
    assert next_delay(60, CycleResult(blocked=True), 1024) == 3600
    assert next_delay(300, CycleResult(blocked=True, retry_after=5000), 1) == 5000


@pytest.mark.parametrize("url", ["postgres://u@h/d", "postgresql://u@h/d"])
def test_provider_urls_are_accepted(url):
    settings = Settings(_env_file=None, database_url=url, ea_club_id="1")
    assert settings.database_url.get_secret_value() == "postgresql+psycopg://u@h/d"
    assert "u@h" not in repr(settings)


@pytest.mark.parametrize(
    "bad",
    [
        {"ea_club_id": "abc"},
        {"ea_club_id": "1" * 33},
        {"ea_game_edition": "a" * 17},
        {"ea_platform": ""},
        {"database_url": "sqlite://"},
        {"poll_interval_seconds": 5},
    ],
)
def test_bad_configuration_is_rejected(bad):
    good = {"database_url": "postgresql://u@h/d", "ea_club_id": "1"}
    with pytest.raises(ValueError):
        Settings(_env_file=None, **{**good, **bad})
