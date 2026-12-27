"""The catalogue of player statistics: where each comes from and how far it can be trusted.

This is the only place that gives an event code a meaning. The evidence behind each status is
in docs/data-inventory.md. Change a status through review, never from a report's output alone.
The code meanings were proposed by the community project
https://github.com/Interactive-63/eafc-pro-clubs-api-research and tested independently here.
"""

import hashlib
import json
from collections import Counter
from collections.abc import Iterable
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from typing import Literal

# Matches played from here on were not available when the catalogue was written, so they test it.
DECLARED = datetime(2026, 12, 27, 12, tzinfo=UTC)

Status = Literal["verified", "named_only", "inferred", "experimental", "contradictory"]
# verified       Internally cross-checkable EA count. Individual attribution is unverified.
# named_only     EA supplies a field but no supported independent comparison.
# inferred       A test that could have failed supports the meaning. No screen of ours has.
# experimental   A plausible community label that nothing here could have refuted.
# contradictory  The evidence conflicts.
VERIFIED: Status = "verified"


@dataclass(frozen=True)
class Statistic:
    name: str
    area: str
    status: Status
    codes: tuple[int, ...] = ()  # Event codes to add up.
    named: str | None = None  # EA's own field for the same count.
    tolerance: int = 0  # Diagnostic grouping only. A measurement always requires equality.
    # Statistics in one family count some of the same actions. Never credit two of them.
    family: str | None = None
    declared: datetime = DECLARED  # Move forward when the codes change.


CATALOGUE = (
    Statistic("goals", "attacking", VERIFIED, (214,), "goals", family="shooting"),
    Statistic("shots", "attacking", VERIFIED, (217, 218), "shots", family="shooting"),
    Statistic("shots_on_target", "attacking", "inferred", (217,), family="shooting"),
    Statistic("shots_on_target_in_box", "attacking", "experimental", (13,), family="shooting"),
    Statistic("penalties_won", "attacking", "inferred", (203,), family="fouls_won"),
    Statistic("assists", "creation", VERIFIED, (11,), "assists", family="chance_creation"),
    Statistic("second_assists", "creation", "inferred", (115,), family="chance_creation"),
    Statistic("shot_creating_passes", "creation", "experimental", (114,), family="chance_creation"),
    Statistic("through_balls", "creation", "inferred", (152,), family="passing"),
    Statistic("crosses_completed", "creation", "inferred", (36,), family="passing"),
    Statistic("switches_of_play", "creation", "experimental", (144,), family="passing"),
    Statistic(
        "passes_completed", "possession", VERIFIED, (215, 153), "passesmade", 2, family="passing"
    ),
    Statistic(
        "passes_attempted",
        "possession",
        VERIFIED,
        (215, 216, 153),
        "passattempts",
        2,
        family="passing",
    ),
    Statistic("passes_forward", "possession", "experimental", (30,), family="passing"),
    Statistic("dribbles_completed", "possession", "inferred", (174,), family="dribbling"),
    Statistic("players_beaten", "possession", "experimental", (112,), family="dribbling"),
    Statistic("possession_lost", "possession", "contradictory", (105, 106, 107), family="losses"),
    Statistic("fouls_won", "possession", "inferred", (4,), family="fouls_won"),
    Statistic(
        "tackles_attempted", "defending", "named_only", named="tackleattempts", family="regains"
    ),
    Statistic(
        "tackles_completed", "defending", "named_only", named="tacklesmade", family="regains"
    ),
    Statistic("tackles_won", "defending", "contradictory", (164,), family="regains"),
    Statistic("standing_tackles_won", "defending", "inferred", (229,), family="regains"),
    Statistic("sliding_tackles_won", "defending", "inferred", (230,), family="regains"),
    Statistic("opponents_dispossessed", "defending", "experimental", (158,), family="regains"),
    Statistic("interceptions", "defending", "inferred", (6,), family="regains"),
    Statistic("possession_won", "defending", "contradictory", (108, 109, 110), family="regains"),
    Statistic("blocks", "defending", "experimental", (5,), family="blocks"),
    Statistic("crosses_blocked", "defending", "experimental", (156,), family="blocks"),
    Statistic("aerials_won_defending", "defending", "experimental", (266,), family="aerials"),
    Statistic("aerials_won_attacking", "attacking", "experimental", (265,), family="aerials"),
    Statistic("out_of_position", "defending", "experimental", (219,)),
    Statistic("saves", "goalkeeping", "contradictory", named="saves", family="saves"),
    Statistic(
        "good_direction_saves",
        "goalkeeping",
        "experimental",
        (267,),
        "goodDirectionSaves",
        family="saves",
    ),
    Statistic("fouls_committed", "discipline", "inferred", (2, 3), family="fouls_committed"),
    Statistic("penalties_conceded", "discipline", "inferred", (94,), family="fouls_committed"),
    Statistic("yellow_cards", "discipline", "experimental", (95, 213), family="fouls_committed"),
)

# Identifies the definitions a report used.
FINGERPRINT = hashlib.sha256(
    json.dumps([asdict(statistic) for statistic in CATALOGUE], default=str).encode()
).hexdigest()


def total(events: Counter[int], codes: Iterable[int]) -> int:
    return sum(events[code] for code in codes)
