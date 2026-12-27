"""The owner's in-game observations: the only direct evidence of a match's phase."""

from datetime import datetime
from typing import Any, Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, ValidationError, model_validator

Phase = Literal["league", "promotion", "relegation"]


class Observation(BaseModel):
    """A `baseline` file. Other keys are allowed and stored, but nothing interprets them."""

    model_config = ConfigDict(extra="allow")

    observed_at: AwareDatetime | None = None
    # The phase shown in game at observed_at, so the one the next league match is played in.
    # Null withdraws an earlier statement for the same time.
    phase: Phase | None = None
    # EA match ID to the phase it was played in. Null withdraws an earlier statement.
    matches: dict[str, Phase | None] = {}

    @model_validator(mode="after")
    def _phase_needs_a_time(self) -> "Observation":
        if self.phase and self.observed_at is None:
            raise ValueError("phase needs observed_at, with a UTC offset")
        return self


def check_observation(raw: Any, now: datetime) -> None:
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


def usable_observation(raw: Any) -> Observation | None:
    """Parse a stored observation. Earlier free-form files may not follow the format."""
    try:
        return Observation.model_validate(raw)
    except ValidationError:
        return None
