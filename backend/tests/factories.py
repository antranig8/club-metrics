"""Synthetic EA payloads. Field names and types mirror live FC 27 responses; every value,
name and ID is invented."""

from typing import Any

import httpx

CLUB_ID = "1001"
OPPONENT_ID = "2001"
CLUB_NAME = "Example FC"
BASE_TIME = 1_790_000_000

LEAGUE_WIN = {"wins": "1", "losses": "0", "ties": "0", "result": "1"}
LEAGUE_LOSS = {"wins": "0", "losses": "1", "ties": "0", "result": "2"}
NO_FLAGS = {"wins": "0", "losses": "0", "ties": "0", "result": "0"}  # Friendlies.


def player(name: str = "Player1", **overrides: Any) -> dict[str, Any]:
    return {
        "archetypeid": "11",
        "assists": "1",
        "ballDiveSaves": "0",
        "cleansheetsany": "0",
        "cleansheetsdef": "0",
        "cleansheetsgk": "0",
        "crossSaves": "0",
        "gameTime": "5400",
        "goals": "2",
        "goalsconceded": "1",
        "goodDirectionSaves": "0",
        "losses": "0",
        "match_event_aggregate_0": "0:1,1:1,100:1",
        "match_event_aggregate_1": "",
        "match_event_aggregate_2": "",
        "match_event_aggregate_3": "",
        "mom": "1",
        "namespace": "1",
        "parrySaves": "0",
        "passattempts": "20",
        "passesmade": "15",
        "playername": name,
        "pos": "forward",
        "punchSaves": "0",
        "rating": "8.70",
        "realtimegame": "900",
        "realtimeidle": "1",
        "redcards": "0",
        "reflexSaves": "0",
        "saves": "0",
        "SCORE": "3",
        "secondsPlayed": "5400",
        "shots": "4",
        "tackleattempts": "6",
        "tacklesmade": "2",
        "userResult": "0",
        "vproattr": "NH",
        "vprohackreason": "0",
        "wins": "1",
        **overrides,
    }


def match_club(club_id: str, name: str, goals: int, against: int, **extra: Any) -> dict[str, Any]:
    return {
        "TEAM": "100",
        "date": str(BASE_TIME),
        "details": {"name": name, "clubId": int(club_id), "teamId": 100, "customKit": {}},
        "gameNumber": "0",
        "goals": str(goals),
        "goalsAgainst": str(against),
        "matchType": "1",
        "score": str(goals),
        "season_id": "0",
        "winnerByDnf": "0",
        **extra,
    }


def match(
    number: int = 1,
    goals: tuple[int, int] = (3, 1),
    players: dict[str, dict[str, Any]] | None = None,
    flags: tuple[dict[str, str], dict[str, str]] = (LEAGUE_WIN, LEAGUE_LOSS),
) -> dict[str, Any]:
    """Match `number` was played `number` hours after BASE_TIME."""
    return {
        "matchId": str(9_000_000 + number),
        "timestamp": BASE_TIME + number * 3600,
        "timeAgo": {"number": 4, "unit": "hours"},
        "clubs": {
            CLUB_ID: match_club(CLUB_ID, CLUB_NAME, *goals, **flags[0]),
            OPPONENT_ID: match_club(OPPONENT_ID, "Opponent A", *goals[::-1], **flags[1]),
        },
        "players": {
            CLUB_ID: {"501": player("Player1"), "502": player("Player2", goals="1", mom="0")}
            if players is None
            else players,
            OPPONENT_ID: {"901": player("Rival1")},
        },
        "aggregate": {CLUB_ID: {"goals": "3"}, OPPONENT_ID: {"goals": "1"}},
    }


class FakeEA:
    """An EA stand-in behind HTTPX's transport interface. Assign to `responses` to change it;
    a callable is invoked with the request, and an httpx.Response is returned as it is."""

    def __init__(self) -> None:
        season = {
            "clubId": CLUB_ID,
            "clubName": CLUB_NAME,
            "platform": "common-gen5",
            "currentDivision": "4",
            "points": "69",
            "gamesPlayed": "40",
            "wins": "20",
            "losses": "15",
            "ties": "5",
            "promotions": "3",
            "relegations": "1",
            "clubInfo": {"name": CLUB_NAME, "clubId": int(CLUB_ID)},
        }
        member = {"name": "Player1", "gamesPlayed": "18", "goals": "2", "ratingAve": "7.4"}
        self.responses: dict[str, Any] = {
            "clubs/info": {CLUB_ID: {"name": CLUB_NAME, "clubId": int(CLUB_ID)}},
            "clubs/overallStats": [
                {
                    "clubId": CLUB_ID,
                    "bestDivision": None,
                    "gamesPlayed": "100",
                    "wins": "50",
                    "losses": "40",
                    "ties": "10",
                    "promotions": "5",
                    "relegations": "2",
                    "wstreak": "2",
                    "unbeatenstreak": "3",
                    "skillRating": "1500",
                }
            ],
            "currentSeasonLeaderboard/search": [{**season, "clubId": "7777"}, season],
            "clubs/matches:leagueMatch": [match(2), match(1)],
            "clubs/matches:playoffMatch": [],
            "clubs/matches:friendlyMatch": [],
            "members/stats": {"members": [member], "positionCount": {"forward": 1}},
            "members/career/stats": {"members": [member], "positionCount": {"forward": 1}},
            "club/playoffAchievements": [],
        }
        self.requests: list[str] = []
        self.asked: list[dict[str, str]] = []  # Their parameters, including those of retries.
        self.transport = httpx.MockTransport(self._handle)

    def _handle(self, request: httpx.Request) -> httpx.Response:
        endpoint = request.url.path.removeprefix("/api/fc/")
        if endpoint == "clubs/matches":
            endpoint += ":" + request.url.params["matchType"]
        self.requests.append(endpoint)
        self.asked.append(dict(request.url.params))
        response = self.responses[endpoint]
        if callable(response):
            response = response(request)
        return (
            response if isinstance(response, httpx.Response) else httpx.Response(200, json=response)
        )
