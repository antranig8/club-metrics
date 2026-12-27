"""Report what the stored evidence can support. It contains no scores and no ranking."""

import hashlib
import json
from collections import Counter, defaultdict
from typing import Any

from sqlalchemy import Engine, select
from sqlalchemy.orm import Session

from app.config import Settings
from app.db.models import (
    Club,
    ClubMatch,
    Match,
    OpponentSnapshot,
    Player,
    PlayerMatchStats,
)
from app.ea.parsing import missing_and_invalid, player_statistics
from app.judging.classification import RULE_VERSION, compare_classifications
from app.judging.participation import assess, human_players, match_clock, measure
from app.judging.policy import ELIGIBLE, EXCLUDED, UNDECIDED, MatchKey, Policy
from app.judging.statistics import FINGERPRINT, VERIFIED

NOTICE = (
    "Coverage only. No scores, no ranking. Phases are retrospective and can depend on later "
    "results. Opponent observations are post-match. Neither is pre-match evidence. "
    "Eligible means admitted by the policy. It does not mean the evidence is sufficient. "
    "Human counts use positive recorded time only. Clock shares use the longest observed duration. "
    "History includes exclusions. Exit flags include zero-time rows and remain unconfirmed. "
    "Measurements show exact internal agreement only. Individual attribution is unverified. "
    "An inflated row denotes a pass surplus, not a known cause. Never credit disputed counts. "
    "Work through other characters is research only and earns no award credit or blame."
)


def configured_club(engine: Engine, settings: Settings) -> int:
    with Session(engine) as session:
        club_id = session.scalar(
            select(Club.id).filter_by(
                edition=settings.ea_game_edition,
                platform=settings.ea_platform,
                ea_club_id=settings.ea_club_id,
            )
        )
    if club_id is None:
        raise LookupError("the club has not been collected yet; run a backfill first")
    return club_id


def evidence_report(engine: Engine, club_id: int, policy: Policy) -> dict[str, Any]:
    connection = engine.connect().execution_options(isolation_level="REPEATABLE READ")
    with connection, Session(connection) as session:
        classified, pending = compare_classifications(session, club_id)
        matches: list[dict[str, Any]] = []
        players: dict[int, _PlayerEvidence] = {}
        inputs: list[Any] = [RULE_VERSION, FINGERPRINT, club_id]

        views = session.execute(
            select(ClubMatch, Match, Club.ea_club_id, OpponentSnapshot)
            .join(Match, Match.id == ClubMatch.match_id)
            .join(Club, Club.id == ClubMatch.club_id)
            .outerjoin(OpponentSnapshot, OpponentSnapshot.club_match_id == ClubMatch.id)
            .where(ClubMatch.club_id == club_id)
            .order_by(Match.played_at, Match.id)
        ).all()
        appearances = defaultdict(list)
        for stats, ea_player_id in session.execute(
            select(PlayerMatchStats, Player.ea_player_id)
            .join(ClubMatch, ClubMatch.id == PlayerMatchStats.club_match_id)
            .join(Player, Player.id == PlayerMatchStats.player_id)
            .where(ClubMatch.club_id == club_id)
            .order_by(PlayerMatchStats.player_id)
        ):
            appearances[stats.club_match_id].append((stats, ea_player_id))

        for view, match, ea_club_id, opponent in views:
            if not policy.in_period(match.played_at):
                continue
            conclusions = classified.get(view.id, {})
            described = {
                aspect: {"value": row.value, "certainty": row.certainty, "source": row.source}
                for aspect, row in sorted(conclusions.items())
            }
            clock = match_clock(match.raw)
            post_match = None
            if (
                opponent is not None
                and str(opponent.raw.get("clubId")) == view.opponent_ea_club_id
                and opponent.observed_at >= match.played_at
            ):
                post_match = {
                    "skill_rating": opponent.skill_rating,
                    "observed_at": opponent.observed_at,
                    "hours_after_match": round(
                        (opponent.observed_at - match.played_at).total_seconds() / 3600, 1
                    ),
                }
            per_player = []
            key = MatchKey(match.edition, match.platform, match.ea_match_id)
            matches.append(
                {
                    "ea_match_id": match.ea_match_id,
                    "award_exclusion": key.award_exclusion,
                    "played_at": match.played_at,
                    "result": view.result,
                    **described,
                    "clock_seconds": clock,
                    "human_players": human_players(match.raw, ea_club_id),
                    "opponent_human_players": human_players(match.raw, view.opponent_ea_club_id),
                    "opponent_strength": None,
                    "post_match_opponent": post_match,
                    "participants": per_player,
                }
            )
            inputs.append(
                [
                    key,
                    match.content_hash,
                    view.result,
                    described,
                    post_match,
                    {aspect: row.evidence for aspect, row in conclusions.items()},
                ]
            )
            squads = match.raw.get("players")
            squad = squads.get(ea_club_id) if isinstance(squads, dict) else None
            for stats, ea_player_id in appearances[view.id]:
                inputs.append([stats.player_id, ea_player_id, stats.raw])
                player = players.setdefault(stats.player_id, _PlayerEvidence())
                if not isinstance(squad, dict) or squad.get(ea_player_id) != stats.raw:
                    verdict = EXCLUDED if key.award_exclusion else UNDECIDED
                    reason = key.award_exclusion or "absent_from_current_revision"
                    player.appearances[verdict] += 1
                    player.excluded[reason] += 1
                    per_player.append(
                        {
                            "player_id": stats.player_id,
                            "verdict": verdict,
                            "reason": reason,
                            "absent_from_current_revision": True,
                        }
                    )
                    continue
                if isinstance(tag := stats.raw.get("playername"), str) and tag:
                    player.gamertag = tag
                participation = assess(stats.raw, clock)
                verdict, reason = policy.judge_appearance(
                    match_key=key,
                    played_at=match.played_at,
                    category=described.get("category", {}).get("value"),
                    completion=described.get("completion", {}).get("value"),
                    clock=clock,
                    seconds=player_statistics(stats.raw)["seconds_played"],
                    participation=participation,
                )
                player.add(stats.raw, participation, verdict, reason, described.get("phase"))
                checked = {
                    name: found
                    for name, found in measure(stats.raw, participation).items()
                    if found["status"] in (VERIFIED, "named_only")
                }
                per_player.append(
                    {
                        "player_id": stats.player_id,
                        "verdict": verdict,
                        "reason": reason,
                        "position": player_statistics(stats.raw)["position"],
                        "participation": participation.status,
                        "statistics": participation.statistics,
                        "comparisons": participation.comparisons,
                        "individual_attribution": "unverified",
                        "measurements": {
                            name: found["value"]
                            for name, found in checked.items()
                            if found["value"] is not None
                        },
                        "disputed": {
                            name: {"named": found["named"], "events": found["events"]}
                            for name, found in checked.items()
                            if found["value"] is None
                        },
                        "possible_early_exit": participation.left_early,
                    }
                )

    return {
        "notice": NOTICE,
        "policy": {
            "name": policy.name,
            "status": policy.status,
            "fingerprint": policy.fingerprint,
            "undecided": policy.undecided,
        },
        "classification_rules": RULE_VERSION,
        "statistics_catalogue": FINGERPRINT,
        # Unchanged evidence and conclusions give the same fingerprint.
        "input_fingerprint": hashlib.sha256(
            json.dumps(inputs, sort_keys=True, default=str).encode()
        ).hexdigest(),
        "classification_needed": bool(pending),
        "coverage": _coverage(matches),
        "players": [
            {"player_id": player_id, **player.report()}
            for player_id, player in sorted(players.items())
        ],
        "matches": matches,
    }


def _coverage(matches: list[dict[str, Any]]) -> dict[str, Any]:
    coverage: dict[str, Any] = {"matches": len(matches)}
    for aspect in ("category", "completion", "phase", "progression"):
        coverage[aspect] = Counter(
            f"{match[aspect]['certainty']}: {match[aspect]['value'] or 'unknown'}"
            for match in matches
            if aspect in match
        )
    coverage["with_post_match_rating"] = sum(
        bool(match["post_match_opponent"])
        and match["post_match_opponent"]["skill_rating"] is not None
        for match in matches
    )
    return coverage


class _PlayerEvidence:
    def __init__(self) -> None:
        self.gamertag: str | None = None
        self.appearances: Counter[str] = Counter()
        self.excluded: Counter[str] = Counter()
        self.roles: Counter[str] = Counter()
        self.phases: Counter[str] = Counter()
        self.statistics: Counter[str] = Counter()
        self.missing: Counter[str] = Counter()
        self.invalid: Counter[str] = Counter()
        self.left_early = 0
        self.full_matches = 0.0

    def add(self, raw, participation, verdict, reason, phase) -> None:
        self.appearances[verdict] += 1
        if reason:
            self.excluded[reason] += 1
        if participation.left_early:
            self.left_early += 1
        if verdict != ELIGIBLE:
            return
        self.roles[player_statistics(raw)["position"] or "unknown"] += 1
        self.statistics[participation.statistics] += 1
        self.full_matches += participation.clock_share or 0
        if phase:
            self.phases[f"{phase['certainty']}: {phase['value'] or 'unknown'}"] += 1
        missing, invalid = missing_and_invalid(raw)
        self.missing.update(missing)
        self.invalid.update(invalid)

    def report(self) -> dict[str, Any]:
        return {
            "gamertag": self.gamertag,
            "appearances": self.appearances,
            "not_counted": self.excluded,
            "possible_early_exits": self.left_early,
            "equivalent_full_matches": round(self.full_matches, 2),
            "roles": self.roles,
            "phases": self.phases,
            "statistics": self.statistics,
            "missing_values": self.missing,
            "invalid_values": self.invalid,
        }
