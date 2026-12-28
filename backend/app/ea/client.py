"""HTTP client for the JSON endpoints behind EA's Clubs website.

These are undocumented and unsupported. The client identifies itself honestly and treats a
refusal (401/403) as final for the cycle; it never tries to look like a browser.
"""

import logging
import random
import time
from collections.abc import Callable
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from typing import Any

import httpx

log = logging.getLogger(__name__)

BASE_URL = "https://proclubs.ea.com/api/fc/"
# EA's edge drops connections that carry HTTPX's default headers, but accepts these.
HEADERS = {"User-Agent": "club-metrics/0.1", "Accept": "application/json"}
MATCH_TYPES = ("leagueMatch", "playoffMatch", "friendlyMatch")
MAX_MATCHES = 10  # EA never returns more, and offers no paging.
REQUEST_TIMEOUT = 15.0  # Seconds to connect, and between parts of a response.


class EAError(Exception):
    """A request that yielded no usable data."""

    def __init__(
        self,
        message: str,
        *,
        status_code: int | None = None,
        attempts: int = 1,
        retry_after: float | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.attempts = attempts
        self.retry_after = retry_after


class EAUnavailableError(EAError):
    """Timeouts, connection failures or 5xx responses that outlasted the retries."""


class EARequestError(EAError):
    """EA rejected the request itself, for example an unknown club or match type."""


class EASchemaError(EAError):
    """EA answered, but not in the expected shape."""


class EABlockedError(EAError):
    """EA refused access or is rate limiting: stop calling it for now."""


class EAInterruptedError(EAError):
    """The worker requested shutdown during a retry wait."""


class EAScopeError(Exception):
    """A request about another club. A programming error, so nothing records it and goes on."""


class EABudgetError(EAError):
    """The cycle ran out of time. What is missing waits for the next one."""


class EAClient:
    def __init__(
        self,
        platform: str,
        *,
        transport: httpx.BaseTransport | None = None,
        sleep: Callable[[float], bool | None] = time.sleep,
        monotonic: Callable[[], float] = time.monotonic,
        max_attempts: int = 3,
        base_delay: float = 1.0,
        max_delay: float = 30.0,
    ) -> None:
        self._platform = platform
        self._sleep = sleep
        self._monotonic = monotonic
        self._deadline: float | None = None
        self._check: Callable[[], None] | None = None
        self._pause: Callable[[float | None], None] | None = None
        self._club_id: str | None = None
        self._max_attempts = max_attempts
        self._base_delay = base_delay
        self._max_delay = max_delay
        self._http = httpx.Client(
            base_url=BASE_URL, headers=HEADERS, timeout=REQUEST_TIMEOUT, transport=transport
        )

    def close(self) -> None:
        self._http.close()

    def start_budget(
        self,
        seconds: float,
        *,
        check: Callable[[], None] | None = None,
        pause: Callable[[float | None], None] | None = None,
        club_id: str | None = None,
    ) -> None:
        """Start no request later than this, or for a club other than `club_id`. Replaces any
        earlier budget."""
        self._check, self._pause, self._club_id = check, pause, club_id
        self._deadline = self._monotonic() + seconds

    def _seconds_left(self) -> float:
        return float("inf") if self._deadline is None else self._deadline - self._monotonic()

    # --- Endpoints -----------------------------------------------------------------------

    def search_clubs(self, name: str) -> list[dict[str, Any]]:
        """Current-season leaderboard entries for clubs whose name contains `name`."""
        entries = self._get_list("currentSeasonLeaderboard/search", clubName=name)
        if any(not isinstance(entry, dict) or "clubId" not in entry for entry in entries):
            raise EASchemaError("currentSeasonLeaderboard/search: invalid club entry")
        return entries

    def season_entry(self, club_id: str, name: str) -> dict[str, Any] | None:
        """The club's own leaderboard entry, or None when EA's search does not include it."""
        return _find_club(self.search_clubs(name), club_id)

    def club_info(self, club_id: str) -> dict[str, Any]:
        data = self._get("clubs/info", clubIds=club_id)
        info = data.get(club_id) if isinstance(data, dict) else None
        if (
            not isinstance(info, dict)
            or not isinstance(info.get("name"), str)
            or not info["name"].strip()
        ):
            raise EASchemaError("clubs/info: response does not describe the requested club")
        return info

    def overall_stats(self, club_id: str) -> dict[str, Any]:
        entry = _find_club(self._get_list("clubs/overallStats", clubIds=club_id), club_id)
        if entry is None:
            raise EASchemaError("clubs/overallStats: response omits the requested club")
        return entry

    def matches(self, club_id: str, match_type: str) -> list[Any]:
        return self._get_list(
            "clubs/matches", clubIds=club_id, matchType=match_type, maxResultCount=MAX_MATCHES
        )

    def member_stats(self, club_id: str) -> dict[str, Any]:
        return self._get_members("members/stats", club_id)

    def member_career_stats(self, club_id: str) -> dict[str, Any]:
        return self._get_members("members/career/stats", club_id)

    def playoff_achievements(self, club_id: str) -> list[Any]:
        return self._get_list("club/playoffAchievements", clubId=club_id)

    # --- Transport -----------------------------------------------------------------------

    def _get_list(self, endpoint: str, **params: Any) -> list[Any]:
        data = self._get(endpoint, **params)
        if not isinstance(data, list):
            raise EASchemaError(f"{endpoint}: expected a list, got {type(data).__name__}")
        return data

    def _get_members(self, endpoint: str, club_id: str) -> dict[str, Any]:
        data = self._get(endpoint, clubId=club_id)
        members = data.get("members") if isinstance(data, dict) else None
        # An existing club always has members, so an empty list is a bad answer, not a fact.
        if not isinstance(members, list) or not members:
            raise EASchemaError(f"{endpoint}: response has no member list")
        if any(
            not isinstance(member, dict)
            or not isinstance(member.get("name"), str)
            or not member["name"].strip()
            for member in members
        ):
            raise EASchemaError(f"{endpoint}: unusable member entry")
        return data

    def _get(self, endpoint: str, **params: Any) -> Any:
        """GET and decode JSON, retrying transient failures with exponential backoff."""
        params = {"platform": self._platform, **params}
        asked = {params[key] for key in ("clubId", "clubIds") if key in params}
        if self._club_id and asked - {self._club_id}:
            raise EAScopeError(f"{endpoint}: only the configured club may be requested")
        for attempt in range(1, self._max_attempts + 1):
            if self._check:
                self._check()
            retry_after = None
            if (left := self._seconds_left()) <= 0:
                raise EABudgetError(f"{endpoint}: no time left", attempts=attempt - 1)
            try:
                response = self._http.get(
                    endpoint, params=params, timeout=min(REQUEST_TIMEOUT, left)
                )
            except httpx.TransportError as exc:
                status, problem = None, type(exc).__name__
            else:
                status, problem = response.status_code, f"HTTP {response.status_code}"
                if status == 200:
                    try:
                        return response.json()
                    except ValueError as exc:
                        raise EASchemaError(
                            f"{endpoint}: response is not JSON", status_code=200, attempts=attempt
                        ) from exc
                retry_after = parse_retry_after(response.headers.get("Retry-After"))
                if self._pause and (status in (401, 403, 429) or retry_after):
                    # Commit before sleeping. A host can kill us even during a short wait.
                    self._pause(retry_after)
                if status in (401, 403):
                    raise EABlockedError(
                        f"{endpoint}: {problem}",
                        status_code=status,
                        attempts=attempt,
                        retry_after=retry_after,
                    )
                # EA reports unknown clubs as HTTP 500; repeating the request cannot help.
                if (
                    status == 500
                    and not retry_after
                    and "CLUBS_ERR_INVALID_CLUB_ID" in response.text
                ):
                    raise EARequestError(
                        f"{endpoint}: EA does not know this club ID on {self._platform}",
                        status_code=status,
                        attempts=attempt,
                    )
                if status != 429 and status < 500:
                    if retry_after:
                        raise EABlockedError(
                            f"{endpoint}: {problem}",
                            status_code=status,
                            attempts=attempt,
                            retry_after=retry_after,
                        )
                    raise EARequestError(
                        f"{endpoint}: {problem}", status_code=status, attempts=attempt
                    )

            too_long = retry_after is not None and retry_after > self._max_delay
            if attempt == self._max_attempts or too_long:
                # A final positive Retry-After still applies to other endpoints this cycle.
                error = EABlockedError if status == 429 or retry_after else EAUnavailableError
                raise error(
                    f"{endpoint}: {problem} after {attempt} attempt(s)",
                    status_code=status,
                    attempts=attempt,
                    retry_after=retry_after,
                )
            ceiling = min(self._max_delay, self._base_delay * 2 ** (attempt - 1))
            delay = max(random.uniform(ceiling / 2, ceiling), retry_after or 0)
            if delay >= self._seconds_left():
                raise EABudgetError(
                    f"{endpoint}: {problem}, no time left to retry",
                    status_code=status,
                    attempts=attempt,
                    retry_after=retry_after,
                )
            log.warning("%s: %s, retrying in %.1fs", endpoint, problem, delay)
            if self._sleep(delay):
                raise EAInterruptedError(
                    f"{endpoint}: shutdown during retry wait",
                    status_code=status,
                    attempts=attempt,
                )
        raise AssertionError("unreachable")


def parse_retry_after(value: str | None) -> float | None:
    """Seconds to wait, from either form of the Retry-After header."""
    if not value:
        return None
    if value.strip().isdigit():
        return min(float(value), 200_000_000_000.0)  # Keep malformed waits representable.
    try:
        when = parsedate_to_datetime(value)
    except ValueError:
        return None
    if when.tzinfo is None:
        when = when.replace(tzinfo=UTC)
    return max(0.0, (when - datetime.now(UTC)).total_seconds())


def _find_club(entries: list[Any], club_id: str) -> dict[str, Any] | None:
    for entry in entries:
        if isinstance(entry, dict) and str(entry.get("clubId")) == club_id:
            return entry
    return None
