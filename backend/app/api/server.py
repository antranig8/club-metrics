"""The private application's web server. It only reads the database.

`serve` listens on this computer without a login. `hosted` adds one for the internet.
"""

import logging
import traceback
from collections.abc import Callable, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated, Literal

import uvicorn
from fastapi import APIRouter, Depends, FastAPI, HTTPException, Query, Request, Response
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import AwareDatetime
from sqlalchemy import Engine, text
from sqlalchemy.exc import SQLAlchemyError
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app.api import schemas
from app.api.access import COOKIE, SESSION, Access, Person
from app.api.archive import Archive, NotFoundError, catalogue
from app.config import SYNTHETIC, AppSettings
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
    "X-Robots-Tag": "noindex, nofollow",  # Pages name people, so search engines stay out.
    "Cache-Control": "no-store",
}
# For a public site: visitors share club-level answers for five minutes instead of each waking the
# database. Answers that name people are never kept, so a withdrawal takes effect at once.
SHARED = "public, max-age=0, s-maxage=300"

Offset = Annotated[int, Query(ge=0, le=1_000_000)]
Limit = Annotated[int, Query(ge=1, le=100)]


def create_app(
    engine: Engine,
    settings: AppSettings,
    *,
    client: Path | None = None,
    clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    access: Access | None = None,
    hosts: Sequence[str] | None = None,
    check_database: Callable[[Engine], None] | None = None,
    public: bool = False,
) -> FastAPI:
    """`hosts` are the public names it answers to over HTTPS. Without them it is local.

    Without `access` everyone who reaches it sees everything, so something else must decide who
    can: this computer's own address, the login that Vercel puts in front, or an owner who made
    it `public`.
    """
    if public and access:
        raise ValueError("a public application cannot have a login")
    archive = Archive(engine, settings)
    scheme = "https" if hosts else "http"
    unchecked = check_database is not None
    # The interactive documentation would load scripts from another host.
    app = FastAPI(title="ClubMetrics", docs_url=None, redoc_url=None, openapi_url=None)

    def is_foreign(request: Request) -> bool:
        origin = request.headers.get("origin")
        if origin:
            return origin != f"{scheme}://{request.headers.get('host')}"
        if hosts and request.method not in ("GET", "HEAD"):
            return True  # Browsers always name the origin of a change.
        return request.headers.get("sec-fetch-site") in ("cross-site", "same-site")

    # Without this check, any website could point its own name at this server and read it.
    allowed = list(hosts or (HOST, "localhost"))
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=allowed, www_redirect=False)

    # Added last, so it is outermost: a refused host and a failure get the headers too.
    @app.middleware("http")
    async def protect(request: Request, call_next):
        if is_foreign(request):
            response = JSONResponse({"detail": "same-origin requests only"}, status_code=403)
        else:
            try:
                response = await call_next(request)
            except Exception as exc:
                place = traceback.extract_tb(exc.__traceback__)[-1]
                # The message is left out, because it can quote rows.
                log.error("%s at %s:%s", type(exc).__name__, place.filename, place.lineno)
                response = JSONResponse({"detail": "something went wrong"}, status_code=500)
        response.headers.update(HEADERS)
        shareable = getattr(request.state, "names_nobody", False)
        if public and shareable and request.method == "GET" and response.status_code == 200:
            response.headers["Cache-Control"] = SHARED
        return response

    @app.exception_handler(NotFoundError)
    def not_found(_request: Request, exc: NotFoundError) -> JSONResponse:
        return JSONResponse({"detail": str(exc)}, status_code=404)

    @app.exception_handler(SQLAlchemyError)
    def database_failed(_request: Request, exc: SQLAlchemyError) -> JSONResponse:
        log.error("database error: %s", type(exc).__name__)  # Messages can quote rows.
        return JSONResponse({"detail": "the database is unavailable"}, status_code=503)

    @app.exception_handler(PermissionError)
    def unsafe_database(_request: Request, exc: PermissionError) -> JSONResponse:
        log.error("%s", exc)
        return JSONResponse({"detail": "the application is not configured safely"}, status_code=503)

    def who(request: Request) -> Person | None:
        return access.person(request.cookies.get(COOKIE), clock()) if access else None

    Who = Annotated[Person | None, Depends(who)]

    def signed_in(person: Who) -> None:
        nonlocal unchecked
        if access and person is None:
            raise HTTPException(401, "sign in first")
        if unchecked:
            check_database(engine)
            unchecked = False

    def role(person: Person | None) -> Literal["owner", "member", "visitor"] | None:
        if public:
            return "visitor"
        if access is None:
            return "owner"
        return person.role if person else None

    def sees_individuals(person: Person | None) -> bool:
        # A visitor may read what the owner made public. Anything more must name the owner alone.
        return role(person) in ("owner", "visitor")

    def names_nobody(request: Request) -> None:
        """Marks the answers that may be kept. A new route is not kept until it says so."""
        request.state.names_nobody = True

    def owner(person: Who) -> None:
        if not sees_individuals(person):
            raise HTTPException(403, "only the owner can see individual players")

    # Every page's data belongs to one of these two, so none is reachable without a login.
    club = APIRouter(prefix="/api", dependencies=[Depends(signed_in), Depends(names_nobody)])
    individuals = APIRouter(prefix="/api", dependencies=[Depends(signed_in), Depends(owner)])

    @club.get("/overview")
    def overview() -> schemas.Overview:
        return archive.overview(clock())

    @club.get("/matches")
    def matches(
        offset: Offset = 0,
        limit: Limit = 25,
        category: Literal["league", "playoff", "friendly"] | None = None,
        result: Literal["win", "draw", "loss", "unknown"] | None = None,
        start: AwareDatetime | None = None,
        end: AwareDatetime | None = None,
    ) -> schemas.MatchPage:
        return archive.matches(offset, limit, category, result, start, end)

    @club.get("/statistics")
    def statistics() -> schemas.Catalogue:
        return catalogue()

    @individuals.get("/matches/{match_id}")
    def match(match_id: str) -> schemas.MatchDetail:
        return archive.match(match_id)

    @individuals.get("/players")
    def players() -> list[schemas.PlayerSummary]:
        return archive.players()

    @individuals.get("/roster")
    def roster() -> schemas.Squad:
        return archive.squad()

    @individuals.get("/squad")
    def squad() -> list[schemas.SquadMember]:
        """The same people without the note on their order. Pages that were open before /roster
        existed still ask here and cannot read anything but a list."""
        return archive.squad().members

    @individuals.get("/players/{player_id}")
    def player(player_id: str, offset: Offset = 0, limit: Limit = 25) -> schemas.PlayerProfile:
        return archive.player(player_id, offset, limit)

    app.include_router(club)
    app.include_router(individuals)

    @app.get("/api/session", dependencies=[Depends(names_nobody)])
    def session(person: Who) -> schemas.Session:
        return schemas.Session(
            login=access is not None,
            name=person.name if person else None,
            role=role(person),
            individuals=sees_individuals(person),
            synthetic=settings.ea_game_edition == SYNTHETIC,
        )

    if access is not None:
        cookie = {"secure": True, "httponly": True, "samesite": "strict"}

        @app.post("/api/session", status_code=204)
        def sign_in(body: schemas.SignIn, response: Response) -> None:
            value = access.sign_in(body.key.strip(), clock())
            if value is None:
                raise HTTPException(401, "this key is not valid")
            response.set_cookie(COOKIE, value, max_age=int(SESSION.total_seconds()), **cookie)

        @app.delete("/api/session", status_code=204)
        def sign_out(response: Response) -> None:
            response.delete_cookie(COOKIE, **cookie)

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
