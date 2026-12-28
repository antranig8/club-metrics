"""Entry point on Vercel. It refuses to start with missing or unsafe settings.

`club-metrics app` remains the way to run the application on one computer.
"""

from fastapi import FastAPI

from app.api.access import Access, parse_people
from app.api.server import CLIENT, create_app, require_reader
from app.config import HostedSettings
from app.db.session import make_engine


def build(settings: HostedSettings) -> FastAPI:
    # Neon's smallest size allows about a hundred connections, and every instance of the
    # function keeps its own.
    engine = make_engine(
        settings.database_url.get_secret_value(),
        read_only=True,
        statement_seconds=20,
        pool_size=2,
        max_overflow=2,
        pool_timeout=10,
    )
    return create_app(
        engine,
        settings,
        client=CLIENT,
        access=Access(
            parse_people(settings.app_people.get_secret_value()),
            settings.app_session_secret.get_secret_value(),
        ),
        hosts=settings.hosts,
        check_database=require_reader,
    )


app = build(HostedSettings())
