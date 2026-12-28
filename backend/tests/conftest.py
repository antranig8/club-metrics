import os
from collections.abc import Callable, Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from app.config import DatabaseSettings, Settings
from app.db.models import Base
from app.db.session import make_engine
from app.ea.client import EAClient
from app.ingestion.collector import Collector
from factories import CLUB_ID, FakeEA
from sqlalchemy import URL, Engine, event, make_url, text
from sqlalchemy.schema import CreateSchema, DropSchema

ROOT = Path(__file__).parents[2]


@pytest.fixture(scope="session")
def alembic_config() -> Config:
    return Config(ROOT / "alembic.ini")


@pytest.fixture(scope="session")
def database_url() -> str:
    url = os.environ.get("TEST_DATABASE_URL")
    if not url:
        pytest.skip("TEST_DATABASE_URL is not set")
    # Still require a dedicated test database even though each invocation is isolated.
    if "test" not in (make_url(url).database or ""):
        pytest.exit("TEST_DATABASE_URL must name a database containing 'test'", returncode=2)
    return url


@pytest.fixture(scope="session")
def migrated_engine(database_url: str, alembic_config: Config) -> Iterator[Engine]:
    """Run the real migrations in a fresh schema, never touching public or DATABASE_URL."""
    settings = DatabaseSettings(_env_file=None, database_url=database_url)
    engine = make_engine(settings.database_url.get_secret_value())
    schema = f"test_{uuid4().hex}"

    @event.listens_for(engine, "do_connect")
    def isolate_connections(_dialect, _record, _args, params):
        params["options"] += f" -c search_path={schema}"

    with engine.begin() as connection:
        connection.execute(CreateSchema(schema))
    alembic_config.attributes["engine"] = engine
    try:
        command.upgrade(alembic_config, "head")
        yield engine
    finally:
        del alembic_config.attributes["engine"]
        with engine.begin() as connection:
            connection.execute(DropSchema(schema, cascade=True))
        engine.dispose()


@pytest.fixture
def engine(migrated_engine: Engine) -> Engine:
    tables = ", ".join(table.name for table in Base.metadata.sorted_tables)
    with migrated_engine.begin() as connection:
        connection.execute(text(f"TRUNCATE {tables} RESTART IDENTITY"))
    return migrated_engine


@pytest.fixture
def databases(database_url: str) -> Iterator[Callable[[], Engine]]:
    """Create empty databases next to the test database, and remove only those."""
    server = make_engine(plain_url(database_url))
    created = []

    def create() -> Engine:
        name = f"clubmetrics_test_{uuid4().hex}"
        with server.connect().execution_options(isolation_level="AUTOCOMMIT") as connection:
            connection.execute(text(f'create database "{name}"'))
        created.append((name, make_engine(plain_url(make_url(database_url).set(database=name)))))
        return created[-1][1]

    yield create
    for name, engine in created:
        engine.dispose()
        with server.connect().execution_options(isolation_level="AUTOCOMMIT") as connection:
            connection.execute(text(f'drop database "{name}" with (force)'))
    server.dispose()


def plain_url(url: str | URL) -> str:
    url = make_url(url).render_as_string(hide_password=False)
    return DatabaseSettings(_env_file=None, database_url=url).database_url.get_secret_value()


@pytest.fixture
def settings(database_url: str) -> Settings:
    return Settings(_env_file=None, database_url=database_url, ea_club_id=CLUB_ID)


@pytest.fixture
def ea() -> FakeEA:
    return FakeEA()


class Clock:
    def __init__(self) -> None:
        self.now = datetime(2026, 12, 1, tzinfo=UTC)

    def __call__(self) -> datetime:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += timedelta(seconds=seconds)


@pytest.fixture
def clock() -> Clock:
    return Clock()


@pytest.fixture
def collector(engine: Engine, ea: FakeEA, settings: Settings, clock: Clock) -> Collector:
    client = EAClient("common-gen5", transport=ea.transport, sleep=lambda _: None)
    return Collector(engine, client, settings, clock=clock)
