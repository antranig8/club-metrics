"""Runtime configuration, read from environment variables or a local .env file."""

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class DatabaseSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", hide_input_in_errors=True)

    database_url: SecretStr

    @field_validator("database_url")
    @classmethod
    def _use_psycopg_driver(cls, value: SecretStr) -> SecretStr:
        """Accept the driverless URLs that hosting providers hand out."""
        url = value.get_secret_value()
        for prefix in ("postgres://", "postgresql://"):
            if url.startswith(prefix):
                url = "postgresql+psycopg://" + url.removeprefix(prefix)
        if not url.startswith("postgresql+psycopg://"):
            raise ValueError("DATABASE_URL must be a PostgreSQL URL")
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
