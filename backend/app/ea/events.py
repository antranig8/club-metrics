"""Read EA's per-player event counters (`match_event_aggregate_0` to `_3`).

EA publishes no dictionary. What each code is believed to mean, and how far that has been
tested, is in app/judging/statistics.py.
"""

from collections import Counter
from typing import Any

from app.ea.parsing import to_int


def parse_events(raw: dict[str, Any]) -> Counter[int] | None:
    """Counts by event code, or None if any bucket is missing or unreadable."""
    events: Counter[int] = Counter()
    for bucket in range(4):
        text = raw.get(f"match_event_aggregate_{bucket}")
        if not isinstance(text, str):
            return None
        for item in filter(None, text.split(",")):
            code, _, count = item.partition(":")
            code, count = to_int(code), to_int(count)
            if code is None or code < 0 or count is None or count < 0:
                return None
            events[code] += count
    return events
