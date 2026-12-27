"""The owner's in-game observations: the only direct evidence of a match's phase, and of what
a statistic means on screen."""

from datetime import datetime
from typing import Annotated, Any, Literal

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    StrictInt,
    ValidationError,
    model_validator,
)

from app.judging.statistics import CATALOGUE

Phase = Literal["league", "promotion", "relegation"]
Count = Annotated[StrictInt, Field(ge=0)]


class PlayerScreen(BaseModel):
    """One player's post-match screens, as shown. Null means not shown or not readable."""

    model_config = ConfigDict(extra="forbid")

    player: str | None = None
    position_played: str | None = None
    statistics: dict[str, Count | None] = {}
    other: dict[str, StrictInt | float | str | None] = {}  # Anything else, by its screen label.

    def has_data(self) -> bool:
        return any(value is not None for value in (*self.statistics.values(), *self.other.values()))


class Observation(BaseModel):
    """A `baseline` file. Other keys are allowed and stored, but nothing interprets them."""

    model_config = ConfigDict(extra="allow")

    observed_at: AwareDatetime | None = None
    # The phase shown in game at observed_at, so the one the next league match is played in.
    # Null withdraws an earlier statement for the same time.
    phase: Phase | None = None
    # EA match ID to the phase it was played in. Null withdraws an earlier statement.
    matches: dict[str, Phase | None] = {}
    # EA match ID to EA player ID. Null withdraws that player's earlier entry.
    screens: dict[str, dict[str, PlayerScreen | None]] = {}

    @model_validator(mode="after")
    def _phase_needs_a_time(self) -> "Observation":
        if self.phase and self.observed_at is None:
            raise ValueError("phase needs observed_at, with a UTC offset")
        return self


def check_observation(raw: Any, now: datetime) -> Observation:
    """Raise ValueError if a file would be stored but misunderstood."""
    try:
        observation = Observation.model_validate(raw)
    except ValidationError as exc:
        problems = (
            f"{'.'.join(map(str, error['loc'])) or 'file'}: {error['msg']}"
            for error in exc.errors()
        )
        raise ValueError("; ".join(problems)) from None
    if observation.observed_at and observation.observed_at > now:
        raise ValueError("observed_at is in the future")
    known = {statistic.name for statistic in CATALOGUE}
    for players in observation.screens.values():
        for screen in players.values():
            if screen and (unknown := sorted(screen.statistics.keys() - known)):
                raise ValueError(f"unknown statistics, use `other`: {', '.join(unknown)}")
    return observation


def usable_observation(raw: Any) -> Observation | None:
    """Parse a stored observation. Earlier free-form files may not follow the format."""
    try:
        return Observation.model_validate(raw)
    except ValidationError:
        return None
