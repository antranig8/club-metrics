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
    MatchClassification,
    OpponentSnapshot,
    Player,
    PlayerMatchStats,
)
from app.ea.parsing import missing_and_invalid, player_statistics
from app.judging.classification import RULE_VERSION, current_classifications
from app.judging.participation import assess, human_players, match_clock
from app.judging.policy import ELIGIBLE, Policy

NOTICE = "Coverage only. No scores, no ranking. Players are listed by internal ID."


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
        classified: dict[int, dict[str, MatchClassification]] = defaultdict(dict)
        for row in session.scalars(current_classifications(club_id)):
            classified[row.club_match_id][row.aspect] = row
        matches: list[dict[str, Any]] = []
        players: dict[int, _PlayerEvidence] = {}
        inputs: list[Any] = []

        views = session.execute(
            select(ClubMatch, Match, Club.ea_club_id, OpponentSnapshot)
            .join(Match, Match.id == ClubMatch.match_id)
            .join(Club, Club.id == ClubMatch.club_id)
            .outerjoin(OpponentSnapshot, OpponentSnapshot.club_match_id == ClubMatch.id)
            .where(ClubMatch.club_id == club_id)
            .order_by(Match.played_at, Match.id)
        ).all()
        appearances = defaultdict(list)
        for stats, gamertag in session.execute(
            select(PlayerMatchStats, Player.gamertag)
            .join(ClubMatch, ClubMatch.id == PlayerMatchStats.club_match_id)
            .join(Player, Player.id == PlayerMatchStats.player_id)
            .where(ClubMatch.club_id == club_id)
            .order_by(PlayerMatchStats.player_id)
        ):
            appearances[stats.club_match_id].append((stats, gamertag))

        for view, match, ea_club_id, opponent in views:
            conclusions = classified.get(view.id, {})
            described = {
                aspect: {"value": row.value, "certainty": row.certainty}
                for aspect, row in sorted(conclusions.items())
            }
            clock = match_clock(match.raw)
            matches.append(
                {
                    "ea_match_id": match.ea_match_id,
                    "played_at": match.played_at,
                    "result": view.result,
                    **described,
                    "clock_seconds": clock,
                    "human_players": human_players(match.raw, ea_club_id),
                    "opponent_human_players": human_players(match.raw, view.opponent_ea_club_id),
                    "opponent_strength": opponent
                    and {
                        "skill_rating": opponent.skill_rating,
                        "hours_after_match": round(
                            (opponent.observed_at - match.played_at).total_seconds() / 3600, 1
                        ),
                    },
                }
            )
            inputs.append(
                [match.ea_match_id, match.content_hash, described, opponent and opponent.raw]
            )
            for stats, gamertag in appearances[view.id]:
                player = players.setdefault(stats.player_id, _PlayerEvidence(gamertag))
                participation = assess(stats.raw, clock)
                verdict, reason = policy.judge_appearance(
                    played_at=match.played_at,
                    category=described.get("category", {}).get("value"),
                    completion=described.get("completion", {}).get("value"),
                    clock=clock,
                    seconds=player_statistics(stats.raw)["seconds_played"],
                    participation=participation,
                )
                player.add(stats.raw, participation, verdict, reason, described.get("phase"))

    outdated = {row.rule_version for rows in classified.values() for row in rows.values()}
    return {
        "notice": NOTICE,
        "policy": {
            "name": policy.name,
            "status": policy.status,
            "fingerprint": policy.fingerprint,
            "undecided": policy.undecided,
        },
        "classification_rules": RULE_VERSION,
        # Unchanged evidence and conclusions give the same fingerprint.
        "input_fingerprint": hashlib.sha256(
            json.dumps(inputs, sort_keys=True).encode()
        ).hexdigest(),
        "classification_needed": len(classified) < len(matches) or bool(outdated - {RULE_VERSION}),
        "coverage": _coverage(matches),
        "players": [
            {"player_id": player_id, **player.report(policy)}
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
    coverage["with_opponent_strength"] = sum(
        bool(match["opponent_strength"]) and match["opponent_strength"]["skill_rating"] is not None
        for match in matches
    )
    return coverage


class _PlayerEvidence:
    def __init__(self, gamertag: str | None) -> None:
        self.gamertag = gamertag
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
        # Counted even when excluded: leaving early must not hide a poor performance.
        self.left_early += bool(participation.left_early)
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

    def report(self, policy: Policy) -> dict[str, Any]:
        minimum = policy.minimum_appearances
        return {
            "gamertag": self.gamertag,
            "appearances": self.appearances,
            "not_counted": self.excluded,
            "left_early": self.left_early,
            "equivalent_full_matches": round(self.full_matches, 2),
            "enough_evidence": None if minimum is None else self.appearances[ELIGIBLE] >= minimum,
            "roles": self.roles,
            "phases": self.phases,
            "statistics": self.statistics,
            "missing_values": self.missing,
            "invalid_values": self.invalid,
        }
