"""Entry point of the backend on Vercel.

It refuses to start with missing or unsafe settings. On one computer, `club-metrics app` runs
the same application.
"""

from fastapi import FastAPI

from app.api.access import Access, parse_people
from app.api.server import create_app, require_reader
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
    access = None
    if settings.app_login == "key":
        access = Access(
            parse_people(settings.app_people.get_secret_value()),
            settings.app_session_secret.get_secret_value(),
        )
    return create_app(
        engine,
        settings,
        access=access,
        hosts=settings.hosts,
        check_database=require_reader,
        public=settings.app_login == "public",
    )


app = build(HostedSettings())
