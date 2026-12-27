"""Versioned rules for what counts as evidence. Weights and scores do not belong here."""

import hashlib
import json
import tomllib
from datetime import datetime
from pathlib import Path
from typing import Annotated, Literal, NamedTuple

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    StrictInt,
    ValidationError,
    model_validator,
)

from app.judging.participation import Participation

DEFAULT_POLICY = Path(__file__).with_name("policy.toml")

ELIGIBLE, EXCLUDED, UNDECIDED = "eligible", "excluded", "undecided"
REQUIRED = ("period_start", "period_end", "categories")

# Owner's single technical pilot. Use the stable Match unique key, never a local row,
# date, lineup, manual note or revisable content hash. Keep the raw ID out of Git.
PILOT_DIGEST = "e45df332ff6ba06e183c0a77ddf9e32643eae6d3229b0573d603d090a2fdb3fb"


class MatchKey(NamedTuple):
    edition: str
    platform: str
    ea_match_id: str

    @property
    def award_exclusion(self) -> str | None:
        digest = hashlib.sha256(json.dumps(self).encode()).hexdigest()
        return "technical_pilot" if digest == PILOT_DIGEST else None


class Policy(BaseModel):
    """None means no filter. For a required field it means the decision has not been made."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(min_length=1, pattern=r"\S")
    status: Literal["proposal", "approved"]
    period_start: AwareDatetime | None = None
    period_end: AwareDatetime | None = None  # Exclusive.
    categories: frozenset[Literal["league", "playoff", "friendly"]] | None = None
    # For testing whether short play distorts evidence. Approved policy has no minimum time, and
    # none may be added without validation. No appearance count can decide sufficiency.
    minimum_forfeit_seconds: Annotated[StrictInt, Field(ge=0)] | None = None
    minimum_player_seconds: Annotated[StrictInt, Field(ge=0)] | None = None

    @model_validator(mode="after")
    def _check(self) -> "Policy":
        if self.period_start and self.period_end and self.period_start >= self.period_end:
            raise ValueError("period_start must be before period_end")
        if self.status == "approved" and self.undecided:
            raise ValueError(f"an approved policy must decide: {', '.join(self.undecided)}")
        if self.status == "approved" and (
            self.categories != {"league", "playoff"}
            or self.minimum_forfeit_seconds is not None
            or self.minimum_player_seconds is not None
        ):
            raise ValueError("approved coverage requires league and playoff without time limits")
        return self

    @property
    def undecided(self) -> list[str]:
        return [name for name in REQUIRED if getattr(self, name) is None]

    @property
    def fingerprint(self) -> str:
        """Identifies the rules themselves, whatever the file's layout or comments."""
        rules = self.model_dump(mode="json")
        rules["technical_pilot"] = PILOT_DIGEST
        if self.categories is not None:
            rules["categories"] = sorted(self.categories)
        return hashlib.sha256(json.dumps(rules, sort_keys=True).encode()).hexdigest()

    def in_period(self, played_at: datetime) -> bool:
        return (self.period_start is None or self.period_start <= played_at) and (
            self.period_end is None or played_at < self.period_end
        )

    def judge_appearance(
        self,
        *,
        match_key: MatchKey,
        played_at: datetime,
        category: str | None,
        completion: str | None,
        clock: int | None,
        seconds: int | None,
        participation: Participation,
    ) -> tuple[str, str | None]:
        """Whether an appearance counts as evidence, and the reason if it does not."""
        if reason := match_key.award_exclusion:
            return EXCLUDED, reason
        if not self.in_period(played_at):
            return EXCLUDED, "outside_period"
        if self.categories is not None:
            if category is None:
                return UNDECIDED, "category_unknown"
            if category not in self.categories:
                return EXCLUDED, "category_not_included"
        if self.minimum_forfeit_seconds is not None and completion != "completed":
            if completion is None or clock is None:
                return UNDECIDED, "completion_unknown"
            if clock < self.minimum_forfeit_seconds:
                return EXCLUDED, "forfeited_too_early"
        if participation.status == "unrecorded":
            return UNDECIDED, "no_playing_time_recorded"
        if seconds is None:
            return UNDECIDED, "playing_time_unknown"
        if self.minimum_player_seconds is not None and seconds < self.minimum_player_seconds:
            return EXCLUDED, "too_little_playing_time"
        return ELIGIBLE, None


def load_policy(path: Path) -> Policy:
    try:
        return Policy.model_validate(tomllib.loads(path.read_text(encoding="utf-8")))
    except ValidationError as exc:
        problems = (
            f"{'.'.join(map(str, error['loc'])) or 'policy'}: {error['msg']}"
            for error in exc.errors()
        )
        raise ValueError("; ".join(problems)) from None
