"""Classify a club's stored matches, keeping every conclusion and the evidence for it.

Source records are only read. Running this again appends rows only where a conclusion or
its evidence changed, so earlier conclusions stay on record.
"""

from collections import Counter
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import Engine, func, select
from sqlalchemy.orm import Session

from app.db.models import (
    ClubMatch,
    ClubSnapshot,
    IngestionRun,
    Match,
    MatchClassification,
    RejectedMatch,
)
from app.db.session import advisory_lock
from app.ea.parsing import to_int
from app.judging.observations import usable_observation
from app.judging.progression import BOTTOM_DIVISION, TOP_DIVISION, Counters, Inference, infer
from app.judging.timeline import LeagueMatch, Reading, Segment, build_segments

# Raise this whenever the same evidence could lead to a different conclusion.
RULE_VERSION = "3"

VERIFIED, INFERRED, AMBIGUOUS, UNAVAILABLE = "verified", "inferred", "ambiguous", "unavailable"
API, RULES, OWNER = "api", "rules", "owner"

# The requested category, and the code EA put in clubs[id].matchType for it.
CATEGORIES = {"leagueMatch": ("league", 1), "playoffMatch": ("playoff", 3)}
CATEGORIES["friendlyMatch"] = ("friendly", 5)


@dataclass(frozen=True)
class Conclusion:
    aspect: str
    value: str | None
    certainty: str
    source: str | None
    evidence: dict[str, Any]


def classify_club(engine: Engine, club_id: int, now: datetime) -> Counter[str]:
    """Bring a club's classifications up to date. Returns new rows by aspect."""
    with (
        advisory_lock(engine, f"club-metrics:classify:{club_id}") as acquired,
        Session(engine.execution_options(isolation_level="REPEATABLE READ")) as session,
        session.begin(),
    ):
        if not acquired:
            raise RuntimeError("another classification of this club is running")
        _, pending = compare_classifications(session, club_id)
        added: Counter[str] = Counter()
        for club_match_id, conclusion in pending:
            session.add(
                MatchClassification(
                    club_match_id=club_match_id,
                    rule_version=RULE_VERSION,
                    classified_at=now,
                    **asdict(conclusion),
                )
            )
            added[conclusion.aspect] += 1
        return added


def compare_classifications(session: Session, club_id: int):
    """Recheck the same snapshot used by the caller. Never serve stale conclusions."""
    current = {
        (row.club_match_id, row.aspect): row
        for row in session.scalars(current_classifications(club_id))
    }
    valid: dict[int, dict[str, MatchClassification]] = {}
    pending = []
    for match_id, conclusion in _conclusions(session, club_id):
        row = current.get((match_id, conclusion.aspect))
        if (
            row is not None
            and row.rule_version == RULE_VERSION
            and Conclusion(row.aspect, row.value, row.certainty, row.source, row.evidence)
            == conclusion
        ):
            valid.setdefault(match_id, {})[row.aspect] = row
        else:
            pending.append((match_id, conclusion))
    return valid, pending


def current_classifications(club_id: int):
    """Select the latest row for each match and aspect."""
    latest = (
        select(func.max(MatchClassification.id))
        .join(ClubMatch, ClubMatch.id == MatchClassification.club_match_id)
        .where(ClubMatch.club_id == club_id)
        .group_by(MatchClassification.club_match_id, MatchClassification.aspect)
    )
    return select(MatchClassification).where(MatchClassification.id.in_(latest))


def _conclusions(session: Session, club_id: int) -> list[tuple[int, Conclusion]]:
    rows = session.execute(
        select(ClubMatch, Match.ea_match_id, Match.played_at, Match.api_match_type, Match.raw)
        .join(Match, Match.id == ClubMatch.match_id)
        .where(ClubMatch.club_id == club_id)
        .order_by(Match.played_at, Match.id)
    ).all()
    found: list[tuple[int, Conclusion]] = []
    league: list[LeagueMatch] = []
    ids: dict[str, int] = {}
    gaps = _gaps(session, club_id)
    uncertain = set()
    for view, ea_match_id, played_at, api_match_type, raw in rows:
        kind = category(api_match_type, raw)
        found.append((view.id, kind))
        found.append((view.id, completion(view.won_by_dnf, view.lost_by_dnf)))
        if kind.value is None:
            # A disputed category could hide a league match, including on a cup feed.
            gaps.append((played_at, played_at))
            uncertain.add(view.id)
        if api_match_type == "leagueMatch":
            league.append(LeagueMatch(view.id, played_at, view.result if kind.value else None))
            if kind.value:
                ids[ea_match_id] = view.id

    stated, seen = _owner_phases(session, club_id, ids)
    segments = build_segments(
        league,
        _readings(session, club_id),
        gaps=gaps,
        phases_by_match={match_id: phase for match_id, (phase, _) in stated.items()},
        phases_by_time=seen,
    )
    for segment in segments:
        for index, inference in enumerate(infer(segment.chain)):
            match_id = segment.matches[index].id
            for conclusion in _progression(segment, index, inference):
                if match_id in uncertain:
                    conclusion = Conclusion(
                        conclusion.aspect, None, UNAVAILABLE, None, {"reason": "category uncertain"}
                    )
                elif conclusion.aspect == "phase" and match_id in stated:
                    phase, observation_id = stated[match_id]
                    evidence = {"observation": observation_id, "rules": conclusion.evidence}
                    conclusion = Conclusion("phase", phase, VERIFIED, OWNER, evidence)
                found.append((match_id, conclusion))
    return found


def category(api_match_type: str, raw: dict[str, Any]) -> Conclusion:
    value, code = CATEGORIES[api_match_type]
    clubs = raw.get("clubs")
    sides = list(clubs.values()) if isinstance(clubs, dict) else []
    parsed = [to_int(side.get("matchType")) for side in sides if isinstance(side, dict)]
    codes = sorted({c for c in parsed if c is not None})
    evidence = {"requested": api_match_type, "codes": codes}
    if codes and codes != [code]:
        return Conclusion("category", None, AMBIGUOUS, API, evidence)
    if len(sides) != 2 or parsed != [code, code]:
        return Conclusion("category", None, UNAVAILABLE, API, evidence)
    return Conclusion("category", value, VERIFIED, API, evidence)


def completion(won_by_dnf: bool | None, lost_by_dnf: bool | None) -> Conclusion:
    """Whether a side did not finish. EA does not say who left or why."""
    evidence = {"won_by_dnf": won_by_dnf, "lost_by_dnf": lost_by_dnf}
    if won_by_dnf is None or lost_by_dnf is None:
        return Conclusion("completion", None, UNAVAILABLE, None, evidence)
    if won_by_dnf and lost_by_dnf:
        return Conclusion("completion", None, AMBIGUOUS, API, evidence)
    value = "opponent_forfeit" if won_by_dnf else "club_forfeit" if lost_by_dnf else "completed"
    return Conclusion("completion", value, VERIFIED, API, evidence)


def _progression(segment: Segment, index: int, inference: Inference) -> list[Conclusion]:
    chain = segment.chain
    if not (chain.season_start or chain.counters or chain.observed_phases):
        evidence = {"reason": "no season counters could be matched to these matches"}
        return [
            Conclusion(aspect, None, UNAVAILABLE, None, evidence)
            for aspect in ("phase", "progression")
        ]
    before = max((p for p in segment.snapshots if p <= index), default=None)
    after = min((p for p in segment.snapshots if p > index), default=None)
    snapshots = {
        "basis": "retrospective",
        "season_start": chain.season_start,
        "observed_phases": {str(k): v for k, v in chain.observed_phases.items()},
        "snapshot_before": None if before is None else segment.snapshots[before],
        "snapshot_after": None if after is None else segment.snapshots[after],
    }
    conclusions = []
    for aspect, possible in (("phase", inference.phases), ("progression", inference.outcomes)):
        evidence = {**snapshots, "possible": list(possible)}
        if inference.contradiction:
            evidence["reason"] = "the counters contradict the known progression rules"
        if len(possible) == 1 and not inference.contradiction:
            conclusions.append(Conclusion(aspect, possible[0], INFERRED, RULES, evidence))
        else:
            conclusions.append(Conclusion(aspect, None, AMBIGUOUS, RULES, evidence))
    return conclusions


def _readings(session: Session, club_id: int) -> list[Reading]:
    rows = session.scalars(
        select(ClubSnapshot)
        .where(
            ClubSnapshot.club_id == club_id,
            ClubSnapshot.source_endpoint == "currentSeasonLeaderboard/search",
        )
        .order_by(ClubSnapshot.observed_at, ClubSnapshot.id)
    )
    readings = []
    for row in rows:
        record = (row.wins, row.ties, row.losses)
        counters = (row.leaderboard_points, row.promotions, row.relegations, row.division_code)
        # A partial or inconsistent reading cannot be placed among the matches.
        if None in record or None in counters or sum(record) != row.games_played:
            continue
        # EA reports division 0 before a club's first match of the season.
        if not TOP_DIVISION <= row.division_code <= BOTTOM_DIVISION:
            continue
        readings.append(Reading(row.id, row.last_observed_at, record, Counters(*counters)))
    return readings


def _gaps(session: Session, club_id: int) -> list[tuple[datetime, datetime]]:
    gaps = [
        (datetime.fromisoformat(gap["after"]), datetime.fromisoformat(gap["before"]))
        for found in session.scalars(
            select(IngestionRun.suspected_gaps).where(
                IngestionRun.club_id == club_id,
                func.jsonb_array_length(IngestionRun.suspected_gaps) > 0,
            )
        )
        for gap in found
        if gap["match_type"] == "leagueMatch"
    ]
    rejected = session.scalars(
        select(RejectedMatch).where(
            RejectedMatch.club_id == club_id,
            RejectedMatch.api_match_type == "leagueMatch",
            RejectedMatch.resolved_at.is_(None),
        )
    )
    for rejection in rejected:
        timestamp = to_int(rejection.raw.get("timestamp")) if _is_dict(rejection.raw) else None
        try:
            played_at = datetime.fromtimestamp(timestamp or 0, UTC)
        except (OverflowError, OSError, ValueError):
            timestamp = None
        if timestamp is None or timestamp < 1_500_000_000:
            # Import time cannot locate the missing game inside a historical window.
            gaps.append((datetime.min.replace(tzinfo=UTC), rejection.first_seen_at))
            continue
        gaps.append((played_at, played_at))
    return gaps


def _is_dict(value: Any) -> bool:
    return isinstance(value, dict)


def _owner_phases(
    session: Session, club_id: int, ids: dict[str, int]
) -> tuple[dict[int, tuple[str, int]], list[tuple[datetime, str]]]:
    """Phases stated per match, with the observation's ID, and phases seen at a time."""
    rows = session.scalars(
        select(ClubSnapshot)
        .where(ClubSnapshot.club_id == club_id, ClubSnapshot.source_endpoint == "manual:in_game")
        .order_by(ClubSnapshot.observed_at, ClubSnapshot.id)
    )
    stated: dict[int, tuple[str, int]] = {}
    seen: dict[datetime, str] = {}
    for row in rows:
        observation = usable_observation(row.raw)
        if observation is None or (
            observation.observed_at and observation.observed_at > row.observed_at
        ):
            continue
        if observation.observed_at and observation.phase:
            seen[observation.observed_at] = observation.phase
        elif observation.observed_at and "phase" in observation.model_fields_set:
            seen.pop(observation.observed_at, None)  # An explicit null withdraws it.
        for ea_match_id, phase in observation.matches.items():
            match_id = ids.get(ea_match_id)
            if match_id is None:
                continue
            if phase is None:
                stated.pop(match_id, None)
            else:
                stated[match_id] = (phase, row.id)
    return stated, sorted(seen.items())
