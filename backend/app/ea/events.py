"""Decode EA's per-player event counters (`match_event_aggregate_0` to `_3`).

EA publishes no dictionary. Only codes that reproduce EA's own named fields are used here;
docs/phase-2.md lists the community's other candidates and what would confirm them.
"""

from collections import Counter
from typing import Any

from app.ea.parsing import to_int

# Goals, assists and shots matched the named field in over 99.7% of rows where the other
# entries agreed. Passes were within two in 97%.
# Shots are on plus off target. Completed passes include those caught offside.
CORROBORATED = {
    "goals": (214,),
    "assists": (11,),
    "shots": (217, 218),
    "passes_completed": (215, 153),
}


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


def corroborated_statistics(events: Counter[int]) -> dict[str, int]:
    return {name: sum(events[code] for code in codes) for name, codes in CORROBORATED.items()}
