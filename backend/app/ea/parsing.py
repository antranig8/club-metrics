"""Turn EA's match payloads into typed values.

EA sends almost every number as a string. Only what identifies a match is mandatory; a
statistic that is missing or unusable becomes None and is noted, and the raw payload is kept.
"""

import hashlib
import json
from dataclasses import dataclass, field
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from typing import Any

MAX_INT = 2**31 - 1  # PostgreSQL integer

_PLAYER_INTEGERS = {
    "goals": "goals",
    "assists": "assists",
    "shots": "shots",
    "passes_attempted": "passattempts",
    "passes_completed": "passesmade",
    "tackles_attempted": "tackleattempts",
    "tackles_completed": "tacklesmade",
    "saves": "saves",
    "goals_conceded": "goalsconceded",
    "red_cards": "redcards",
    "seconds_played": "secondsPlayed",
}
_PLAYER_FLAGS = {
    "clean_sheet_defender": "cleansheetsdef",
    "clean_sheet_goalkeeper": "cleansheetsgk",
    "man_of_the_match": "mom",
}


class MatchParseError(ValueError):
    """The payload lacks something needed to identify the match."""


@dataclass
class ParsedPlayer:
    ea_player_id: str
    gamertag: str | None
    stats: dict[str, Any]  # PlayerMatchStats column values


@dataclass
class ParsedMatch:
    ea_match_id: str
    played_at: datetime
    content_hash: str
    club: dict[str, Any]  # ClubMatch column values
    players: list[ParsedPlayer]
    participants_complete: bool
    raw: dict[str, Any]
    warnings: list[str] = field(default_factory=list)


def to_int(value: Any) -> int | None:
    if isinstance(value, bool) or not isinstance(value, (int, str)):
        return None
    try:
        number = int(value)
    except ValueError:
        return None
    return number if abs(number) <= MAX_INT else None


def to_flag(value: Any) -> bool | None:
    return {0: False, 1: True}.get(to_int(value))


def to_count(value: Any) -> int | None:
    number = to_int(value)
    return number if number is not None and number >= 0 else None


def _valid_id(value: Any) -> bool:
    return (
        isinstance(value, str)
        and 0 < len(value) <= 32
        and value.strip() == value
        and value.isprintable()
    )


def to_rating(value: Any) -> Decimal | None:
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        return None
    try:
        number = Decimal(str(value))
    except InvalidOperation:
        return None
    return number if number.is_finite() and 0 <= number <= 10 else None


def content_hash(match: Any) -> str:
    """Hash of the match facts, ignoring parts that change without the match changing:
    the relative `timeAgo`, and each club's current name and kit in `details`."""
    if isinstance(match, dict):
        match = {k: v for k, v in match.items() if k != "timeAgo"}
        if isinstance(match.get("clubs"), dict):
            match["clubs"] = {
                club_id: {k: v for k, v in club.items() if k != "details"}
                if isinstance(club, dict)
                else club
                for club_id, club in match["clubs"].items()
            }
    canonical = json.dumps(match, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode()).hexdigest()


def parse_match(raw: Any, club_id: str) -> ParsedMatch:
    """Normalize `raw` from the point of view of `club_id`."""
    if not isinstance(raw, dict):
        raise MatchParseError("match is not an object")
    match_id = raw.get("matchId")
    if isinstance(match_id, bool) or not isinstance(match_id, (int, str)) or not str(match_id):
        raise MatchParseError("missing matchId")
    if not _valid_id(str(match_id)):
        raise MatchParseError("invalid matchId")

    clubs = raw.get("clubs")
    club = clubs.get(club_id) if isinstance(clubs, dict) else None
    if not isinstance(club, dict):
        raise MatchParseError("the tracked club is not in the match")

    warnings: list[str] = []
    players = raw.get("players")
    entries = players.get(club_id) if isinstance(players, dict) else None
    participants = _parse_players(entries, warnings)
    return ParsedMatch(
        ea_match_id=str(match_id),
        played_at=_parse_timestamp(raw.get("timestamp")),
        content_hash=content_hash(raw),
        club=_parse_club(club, clubs, club_id, warnings),
        players=participants,
        participants_complete=bool(participants) and len(participants) == len(entries),
        raw=raw,
        warnings=warnings,
    )


def _parse_timestamp(value: Any) -> datetime:
    """Unix seconds. The range check catches a switch to milliseconds."""
    seconds = to_int(value)
    if seconds is None or seconds < 1_500_000_000:
        raise MatchParseError("missing or implausible timestamp")
    return datetime.fromtimestamp(seconds, UTC)


def _parse_club(
    club: dict[str, Any], clubs: dict[str, Any], club_id: str, warnings: list[str]
) -> dict[str, Any]:
    opponent_id = next((key for key in clubs if key != club_id), None)
    opponent = clubs.get(opponent_id)
    if not isinstance(opponent, dict):
        opponent = {}
    details = opponent.get("details")

    goals_for, goals_against = to_count(club.get("goals")), to_count(club.get("goalsAgainst"))
    if goals_for is None or goals_against is None:
        warnings.append("unusable score")

    result, source = _parse_result(club, goals_for, goals_against)
    if result is None:
        warnings.append("undetermined result")

    return {
        "opponent_ea_club_id": opponent_id,
        "opponent_name": _text(details.get("name")) if isinstance(details, dict) else None,
        "goals_for": goals_for,
        "goals_against": goals_against,
        "result": result,
        "result_source": source,
        "won_by_dnf": to_flag(club.get("winnerByDnf")),
        "lost_by_dnf": to_flag(opponent.get("winnerByDnf")),
    }


def _parse_result(
    club: dict[str, Any], goals_for: int | None, goals_against: int | None
) -> tuple[str | None, str | None]:
    flags = {
        "win": to_flag(club.get("wins")),
        "loss": to_flag(club.get("losses")),
        "draw": to_flag(club.get("ties")),
    }
    raised = [result for result, flag in flags.items() if flag]
    if len(raised) == 1:
        return raised[0], "ea"
    # EA leaves every flag at zero for friendlies. Missing or contradictory flags are unknown.
    all_zero = all(flag is False for flag in flags.values())
    if all_zero and goals_for is not None and goals_against is not None:
        if goals_for == goals_against:
            return "draw", "score"
        return ("win" if goals_for > goals_against else "loss"), "score"
    return None, None


def player_statistics(raw: dict[str, Any]) -> dict[str, Any]:
    """Typed statistics by column name. Missing and invalid values both become None."""
    stats: dict[str, Any] = {
        column: to_count(raw.get(key)) for column, key in _PLAYER_INTEGERS.items()
    }
    stats |= {column: to_flag(raw.get(key)) for column, key in _PLAYER_FLAGS.items()}
    stats["rating"] = to_rating(raw.get("rating"))
    position = _text(raw.get("pos"))
    stats["position"] = position if position and len(position) <= 32 else None
    return stats


def missing_and_invalid(raw: dict[str, Any]) -> tuple[list[str], list[str]]:
    """Separate the statistics EA did not send from those it sent in an unusable form."""
    keys = {**_PLAYER_INTEGERS, **_PLAYER_FLAGS, "rating": "rating", "position": "pos"}
    unusable = [column for column, value in player_statistics(raw).items() if value is None]
    missing = [column for column in unusable if raw.get(keys[column]) is None]
    return missing, [column for column in unusable if column not in missing]


def _parse_players(entries: Any, warnings: list[str]) -> list[ParsedPlayer]:
    if not isinstance(entries, dict) or not entries:
        warnings.append("no participants")
        return []

    parsed = []
    for player_id, raw in entries.items():
        if not isinstance(raw, dict) or not _valid_id(player_id):
            warnings.append("unusable player entry")
            continue
        stats = player_statistics(raw)
        unusable = sorted(column for column, value in stats.items() if value is None)
        if unusable:
            warnings.append(f"unusable player statistics: {', '.join(unusable)}")
        stats["raw"] = raw
        parsed.append(ParsedPlayer(player_id, _text(raw.get("playername")), stats))
    return parsed


def _text(value: Any) -> str | None:
    return value if isinstance(value, str) and value else None
