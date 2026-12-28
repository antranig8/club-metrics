"""Runtime configuration, read from environment variables or a local .env file."""

import re
from datetime import date, datetime
from typing import Literal, Self

from pydantic import (
    AwareDatetime,
    Field,
    HttpUrl,
    SecretStr,
    field_validator,
    model_validator,
)
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import make_url
from sqlalchemy.exc import ArgumentError


class BackupSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", hide_input_in_errors=True)

    # The public half of the key from `backup-key`. With it, `backup` writes encrypted copies only.
    # Set but blank is a mistake, never a request for a readable copy.
    backup_recipient: str | None = None
    # Requested after each successful `backup-check`. The monitor alerts when it stops hearing.
    backup_heartbeat_url: HttpUrl | None = Field(default=None, repr=False)


class DatabaseSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", hide_input_in_errors=True)

    database_url: SecretStr
    # An empty database. `restore` fills it and refuses any other.
    restore_database_url: SecretStr | None = None

    @field_validator("database_url", "restore_database_url")
    @classmethod
    def _use_psycopg_driver(cls, value: SecretStr | None) -> SecretStr | None:
        """Accept the driverless URLs that hosting providers hand out."""
        if value is None:
            return None
        url = value.get_secret_value()
        for prefix in ("postgres://", "postgresql://"):
            if url.startswith(prefix):
                url = "postgresql+psycopg://" + url.removeprefix(prefix)
        if not url.startswith("postgresql+psycopg://"):
            raise ValueError("must be a PostgreSQL URL")
        try:
            parsed = make_url(url)
        except (ArgumentError, ValueError):
            raise ValueError("must be a valid PostgreSQL URL") from None
        # The collection lock belongs to a session. Transaction pooling hands the session to
        # someone else after each statement, so two collectors could both believe they hold it.
        if {
            "host",
            "hostaddr",
            "port",
            "service",
            "dbname",
            "user",
            "password",
        } & parsed.query.keys():
            raise ValueError("specify the connection target only in the URL authority and path")
        if "-pooler." in (parsed.host or "").lower() or parsed.port == 6543:
            raise ValueError("needs a direct or session connection, not a transaction pooler")
        return SecretStr(url)


class Settings(DatabaseSettings):
    ea_club_id: str = Field(pattern=r"^[0-9]+$", max_length=32)
    ea_club_name: str = ""
    ea_platform: str = Field(default="common-gen5", min_length=1, max_length=32)
    ea_game_edition: str = Field(default="fc27", min_length=1, max_length=16)
    # EA marks responses cacheable for 300 seconds; the floor keeps a typo from hammering it.
    poll_interval_seconds: int = Field(default=300, ge=60)
    aggregate_interval_seconds: int = Field(default=3600, ge=300)
    log_level: str = "INFO"
    # Collection without a person starting it is refused unless this lies in the future. It
    # records the owner's approval, ends a trial and stops before EA moves to a new edition.
    unattended_until: AwareDatetime | None = None
    # The club that approval covers, as edition/platform/ID. Anything else is refused before the
    # first request, so a changed EA_CLUB_ID cannot carry the approval to another club.
    unattended_club: str = ""
    # No request starts after this. Hosts stop a run without warning, commonly after 300 seconds.
    cycle_budget_seconds: int = Field(default=240, ge=60, le=900)
    # Requested after each successful unattended sync. The monitor alerts when it stops hearing.
    heartbeat_url: HttpUrl | None = Field(default=None, repr=False)
    # Requested only when the whole scheduled job succeeded, classification included.
    job_heartbeat_url: HttpUrl | None = Field(default=None, repr=False)

    @property
    def club_key(self) -> str:
        return f"{self.ea_game_edition}/{self.ea_platform}/{self.ea_club_id}"

    def allows_unattended(self, now: datetime) -> bool:
        return (
            self.unattended_until is not None
            and now < self.unattended_until
            and self.unattended_club == self.club_key
        )


SYNTHETIC = "synthetic"  # The edition of invented data, so real and invented records never mix.


class AppSettings(Settings):
    """The application reads through its own role, so it never needs the owner's address."""

    database_url: SecretStr = Field(validation_alias="APP_DATABASE_URL")
    # May start the hold earlier than the catalogue declaration.
    # Unset holds everything that could still test the statistics catalogue.
    app_hold_after: AwareDatetime | None = None
    # EA's rating and man of the match. Invented players always show them.
    app_show_ea_rating: bool = False
    # People the application never shows, separated by commas: EA player IDs, or any gamertag
    # they use or used. A name keeps working once their first match gives them an ID.
    # The word none says that nobody withdrew.
    app_hidden_players: str = ""
    # Everyone in the club until this moment has been told about the archive. Whoever appears
    # later is not shown until it is moved forward. Unset shows everyone who did not withdraw.
    app_informed_at: AwareDatetime | None = None
    # Gamertags, separated by commas, that end the squad on the Ballon d'Or page, in this order.
    app_squad_last: str = ""
    # `ID:number` or `gamertag:number` for each shirt, separated by commas. EA does not supply
    # numbers. A gamertag counts only while it can mean one person, an ID always.
    app_shirt_numbers: str = Field(
        default="", pattern=r"^\s*([^,:]+:\s*[1-9]\d?\s*(,[^,:]+:\s*[1-9]\d?\s*)*)?$"
    )

    @field_validator("app_hidden_players")
    @classmethod
    def _separates_people(cls, value: str) -> str:
        """A gamertag may contain spaces. Anything that looks like a list without commas would
        hide nobody, and neither would quotes or signs alone, so they are refused."""
        for entry in map(str.strip, value.split(",")):
            if re.search(r"[;|\n\r\t\uff0c\u3001\uff1b]", entry) or re.fullmatch(
                r"\d+(\s+\d+)+", entry
            ):
                raise ValueError("separate people with commas")
            if entry and ('"' in entry or not re.search(r"\w", entry)):
                raise ValueError("write names and IDs without quotes")
        return value

    @property
    def withdrawn(self) -> list[str]:
        """The people to hide, as they were entered."""
        entries = [entry.strip() for entry in self.app_hidden_players.split(",") if entry.strip()]
        return [] if [entry.casefold() for entry in entries] == ["none"] else entries


class HostedSettings(AppSettings):
    """The application on the internet. Anything missing or unsafe keeps it from starting."""

    model_config = SettingsConfigDict(env_file=None)

    # "key" asks everyone for their own key. "vercel" relies on Vercel's login alone, so whoever
    # passes it sees everything. The application cannot tell whether that login is switched on.
    # "public" lets everyone read what the application shows, without a login.
    app_login: Literal["key", "vercel", "public"] = "key"
    # One name:role:digest per person, as `club-metrics key` prints them.
    app_people: SecretStr | None = None
    app_session_secret: SecretStr | None = Field(default=None, min_length=32)
    # The day the owner approved hosting private data. Unset allows synthetic data only.
    app_private_approved: date | None = None
    # Set by Vercel. Requests for any other host are refused.
    vercel_env: Literal["production", "preview"]
    vercel_url: str = Field(min_length=1)
    vercel_branch_url: str = ""
    vercel_project_production_url: str = ""

    @property
    def hosts(self) -> list[str]:
        hosts = [self.vercel_url, self.vercel_branch_url]
        if self.vercel_env == "production":
            hosts.append(self.vercel_project_production_url)
        return [host for host in hosts if host]

    @model_validator(mode="after")
    def _is_safe_to_host(self) -> Self:
        approved = self.app_private_approved and self.vercel_env == "production"
        if self.ea_game_edition != SYNTHETIC and not approved:
            raise ValueError("private data needs APP_PRIVATE_APPROVED, in production only")
        if self.app_login == "key" and not (self.app_people and self.app_session_secret):
            raise ValueError("signing in by key needs APP_PEOPLE and APP_SESSION_SECRET")
        if self.app_login == "public" and self.ea_game_edition != SYNTHETIC:
            # Both start empty after a recovery or in a new project. Nobody may reappear by that.
            # A blank value is no answer, whether it was left out, emptied or lost its entries.
            if not self.withdrawn and self.app_hidden_players.strip().casefold() != "none":
                raise ValueError("a public site needs APP_HIDDEN_PLAYERS, or the word none")
            if self.app_informed_at is None:
                raise ValueError("a public site needs APP_INFORMED_AT")
        query = make_url(self.database_url.get_secret_value()).query
        # Encryption alone would accept any server. Either of these proves which one answers.
        if query.get("sslmode") != "verify-full" and not (
            query.get("sslmode") == "require" and query.get("channel_binding") == "require"
        ):
            raise ValueError("APP_DATABASE_URL needs sslmode and channel_binding set to require")
        return self
