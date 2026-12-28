"""Fill an empty, migrated database with invented matches, through the real collector.

    DATABASE_URL=... uv run python scripts/synthetic_archive.py

Nothing contacts EA. Every record carries the edition "synthetic", which the application
treats as a separate club. A database that holds any other edition is refused.
"""

import random
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

from app.config import SYNTHETIC, DatabaseSettings, Settings
from app.db.models import Club
from app.db.session import make_engine
from app.ea.client import EAClient
from app.ingestion.collector import Collector
from app.judging.classification import classify_club
from app.judging.evidence import configured_club
from sqlalchemy import select

sys.path.insert(0, str(Path(__file__).parents[1] / "backend/tests"))
from factories import CLUB_ID, LEAGUE_LOSS, LEAGUE_WIN, NO_FLAGS, FakeEA, match, player

DRAW = {"wins": "0", "losses": "0", "ties": "1", "result": "4"}
SQUAD = {
    "501": ("Zelda", "forward"),
    "502": ("Bramble", "midfielder"),
    "503": ("Mika", "midfielder"),
    "504": ("Orin", "defender"),
    "505": ("Tamsin", "defender"),
    "506": ("Pell", "goalkeeper"),
}
MATCHES = 36
SKIPPED = 20  # EA counts this league match, but no window ever shows it.


def appearance(rng: random.Random, name: str, position: str) -> dict:
    goals, assists, misses = rng.choice([0, 0, 1, 2]), rng.choice([0, 0, 1]), rng.randint(0, 3)
    made, lost = rng.randint(8, 30), rng.randint(1, 9)
    # Now and then EA's two sources disagree, as they do in real responses.
    surplus = rng.choice([0, 0, 0, 0, 5])
    events = {214: goals, 11: assists, 217: goals, 218: misses, 215: made - surplus, 216: lost}
    return player(
        name,
        pos=position,
        goals=str(goals),
        assists=str(assists),
        shots=str(goals + misses),
        passesmade=str(made),
        passattempts=str(made + lost),
        rating=f"{rng.uniform(5.5, 9.5):.2f}",
        mom="0",
        match_event_aggregate_0=",".join(f"{k}:{v}" for k, v in events.items()),
    )


def invent(now: datetime) -> list[tuple[str, datetime, dict]]:
    """(match type, time, payload), oldest first. The newest fall under the evidence hold."""
    rng = random.Random(27)
    found = []
    for number in range(1, MATCHES + 1):
        played = now - timedelta(hours=1 + 42 * (MATCHES - number))
        kind = "friendly" if number % 9 == 0 else "playoff" if number > 32 else "league"
        ours, theirs = rng.randint(0, 5), rng.randint(0, 4)
        flags = (DRAW, DRAW)
        if kind == "friendly":
            flags = (NO_FLAGS, NO_FLAGS)
        elif ours != theirs:
            flags = (LEAGUE_WIN, LEAGUE_LOSS) if ours > theirs else (LEAGUE_LOSS, LEAGUE_WIN)
        squad = rng.sample(sorted(SQUAD), rng.randint(3, len(SQUAD)))
        payload = match(
            number,
            goals=(ours, theirs),
            players={person: appearance(rng, *SQUAD[person]) for person in squad},
            flags=flags,
        )
        for club in payload["clubs"].values():
            club["matchType"] = {"league": "1", "playoff": "2", "friendly": "5"}[kind]
        found.append((kind, played, payload | {"timestamp": int(played.timestamp())}))
    return found


def fill(settings: Settings, now: datetime) -> dict[str, int]:
    engine = make_engine(settings.database_url.get_secret_value())
    ea = FakeEA()
    clock = now
    client = EAClient(settings.ea_platform, transport=ea.transport, sleep=lambda _: None)
    collector = Collector(engine, client, settings, clock=lambda: clock)
    try:
        with engine.connect() as connection:
            if editions := connection.scalars(select(Club.edition).distinct()).all():
                raise SystemExit(f"refused: this database already holds {sorted(editions)}")
        history = invent(now)
        for seen in range(4, MATCHES + 1, 4):
            clock = history[seen - 1][1] + timedelta(minutes=50)
            for kind in ("league", "playoff", "friendly"):
                window = [
                    payload
                    for number, (of, _, payload) in enumerate(history[:seen], 1)
                    if of == kind and number != SKIPPED
                ]
                ea.responses[f"clubs/matches:{kind}Match"] = window[:-11:-1]
            counted = sum(kind == "league" for kind, _, _ in history[:seen])
            for entry in ea.responses["currentSeasonLeaderboard/search"]:
                entry["gamesPlayed"] = str(counted)
            result = collector.run(force_aggregates=True)
            if result.status != "success":
                raise SystemExit(f"a synthetic cycle ended as {result.status}")
        clock = now
        collector.run(force_aggregates=True)
        conclusions = classify_club(engine, configured_club(engine, settings), now)
        return {"cycles": MATCHES // 4 + 1, "conclusions": conclusions.total()}
    finally:
        client.close()
        engine.dispose()


if __name__ == "__main__":
    # The database is read from the environment only. Everything else is fixed.
    database = DatabaseSettings(_env_file=None)
    print(
        fill(
            Settings(
                _env_file=None,
                database_url=database.database_url,
                ea_club_id=CLUB_ID,
                ea_game_edition=SYNTHETIC,
            ),
            datetime.now(UTC),
        )
    )
