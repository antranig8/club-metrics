"""The private application's web server. It listens on this computer and only reads."""

import logging
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated, Literal

import uvicorn
from fastapi import FastAPI, Query, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import Engine, text
from sqlalchemy.exc import SQLAlchemyError
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app.api import schemas
from app.api.archive import Archive, NotFoundError, catalogue
from app.config import AppSettings
from app.db.session import make_engine

log = logging.getLogger(__name__)

HOST = "127.0.0.1"
CLIENT = Path("frontend/dist")
HEADERS = {
    # The client is entirely ours. Nothing is loaded from or sent to another host.
    "Content-Security-Policy": "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; "
    "form-action 'none'",
    "Cross-Origin-Resource-Policy": "same-origin",
    "Referrer-Policy": "no-referrer",
    "X-Content-Type-Options": "nosniff",
    "Cache-Control": "no-store",
}

Offset = Annotated[int, Query(ge=0, le=1_000_000)]
Limit = Annotated[int, Query(ge=1, le=100)]


def create_app(
    engine: Engine,
    settings: AppSettings,
    *,
    client: Path | None = None,
    clock: Callable[[], datetime] = lambda: datetime.now(UTC),
) -> FastAPI:
    archive = Archive(engine, settings)
    # The interactive documentation would load scripts from another host.
    app = FastAPI(title="ClubMetrics", docs_url=None, redoc_url=None, openapi_url=None)

    @app.middleware("http")
    async def protect(request: Request, call_next):
        origin = request.headers.get("origin")
        site = request.headers.get("sec-fetch-site")
        if (origin and origin != f"http://{request.headers.get('host')}") or site in (
            "cross-site",
            "same-site",
        ):
            response = JSONResponse({"detail": "local requests only"}, status_code=403)
        else:
            response = await call_next(request)
        response.headers.update(HEADERS)
        return response

    # Without this check, any website could point its own name at this server and read it.
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=[HOST, "localhost"])

    @app.exception_handler(NotFoundError)
    def not_found(_request: Request, exc: NotFoundError) -> JSONResponse:
        return JSONResponse({"detail": str(exc)}, status_code=404)

    @app.exception_handler(SQLAlchemyError)
    def database_failed(_request: Request, exc: SQLAlchemyError) -> JSONResponse:
        log.error("database error: %s", type(exc).__name__)  # Messages can quote rows.
        return JSONResponse({"detail": "the database is unavailable"}, status_code=503)

    @app.get("/api/overview")
    def overview() -> schemas.Overview:
        return archive.overview(clock())

    @app.get("/api/matches")
    def matches(
        offset: Offset = 0,
        limit: Limit = 25,
        category: Literal["league", "playoff", "friendly"] | None = None,
    ) -> schemas.MatchPage:
        return archive.matches(offset, limit, category)

    @app.get("/api/matches/{match_id}")
    def match(match_id: str) -> schemas.MatchDetail:
        return archive.match(match_id)

    @app.get("/api/players")
    def players() -> list[schemas.PlayerSummary]:
        return archive.players()

    @app.get("/api/players/{player_id}")
    def player(player_id: str, offset: Offset = 0, limit: Limit = 25) -> schemas.PlayerProfile:
        return archive.player(player_id, offset, limit)

    @app.get("/api/statistics")
    def statistics() -> schemas.Catalogue:
        return catalogue()

    if client is not None and client.is_dir():
        app.mount("/", StaticFiles(directory=client, html=True))
    return app


READ_TABLES = (
    "clubs",
    "players",
    "club_memberships",
    "matches",
    "match_revisions",
    "club_matches",
    "player_match_stats",
    "rejected_matches",
    "club_snapshots",
    "player_stat_snapshots",
    "match_classifications",
    "ingestion_runs",
)


def require_reader(engine: Engine) -> None:
    """Check a dedicated login in the application's public schema before listening."""
    with engine.connect() as connection:
        forbidden = "DELETE, TRUNCATE, TRIGGER"
        # Earlier servers reject MAINTAIN even in a privilege inquiry.
        if connection.dialect.server_version_info >= (17,):
            forbidden += ", MAINTAIN"
        unsafe = connection.scalar(
            text("""
                select rolsuper or rolcreaterole or rolcreatedb or rolreplication or rolbypassrls
                    or current_user <> session_user
                    or current_schema() is distinct from 'public'
                    or has_database_privilege(current_database(), 'CREATE')
                    or has_schema_privilege('public', 'CREATE')
                    or exists (select from pg_auth_members where member = r.oid)
                    or exists (
                        select from unnest(cast(:tables as text[])) t
                        where not has_table_privilege(t, 'SELECT')
                    )
                    or exists (
                        select from pg_class c where c.relnamespace = 'public'::regnamespace
                        and c.relkind in ('r', 'p', 'v', 'm', 'f', 'S')
                        and (c.relowner = r.oid
                             or has_table_privilege(c.oid, :forbidden)
                             or has_any_column_privilege(c.oid, 'SELECT WITH GRANT OPTION')
                             or has_any_column_privilege(c.oid, 'INSERT, UPDATE, REFERENCES')
                             or (c.relkind = 'S' and has_sequence_privilege(c.oid, 'USAGE, UPDATE'))
                             or (c.relname <> all(cast(:tables as text[]))
                                 and has_any_column_privilege(c.oid, 'SELECT')))
                    )
                from pg_roles r where rolname = current_user
            """),
            {"tables": list(READ_TABLES), "forbidden": forbidden},
        )
    if unsafe is not False:
        raise PermissionError(
            "APP_DATABASE_URL needs a dedicated reader with the grants in scripts/reader_role.sql"
        )


def serve(settings: AppSettings, port: int) -> None:
    if not CLIENT.is_dir():
        log.warning("%s is missing, so only /api is served; see docs/private-app.md", CLIENT)
    engine = make_engine(settings.database_url.get_secret_value(), read_only=True)
    try:
        require_reader(engine)
        app = create_app(engine, settings, client=CLIENT)
        # Paths contain player IDs, so requests are not logged.
        uvicorn.run(
            app, host=HOST, port=port, access_log=False, server_header=False, proxy_headers=False
        )
    finally:
        engine.dispose()
