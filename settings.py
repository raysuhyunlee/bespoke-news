"""Startup config + env loading and validation.

All settings live in `.env` (loaded via pydantic-settings into `Settings`).
Feeds and interests stay as their own content files under config/.

Everything fails fast with clear errors if required values are missing/malformed.
"""

from __future__ import annotations

from pathlib import Path

import yaml
from loguru import logger
from pydantic import BaseModel, Field, ValidationError, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parent
CONFIG_DIR = ROOT / "config"
EXAMPLE_DIR = ROOT / "config.example"

FEEDS_PATH = CONFIG_DIR / "feeds.yaml"
INTERESTS_PATH = CONFIG_DIR / "interests.md"

PROVIDERS = {"anthropic", "openai", "gemini"}


class Settings(BaseSettings):
    """All settings, loaded from .env / process env. Validated at startup."""

    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    # Discord
    discord_token: str = Field(..., alias="DISCORD_TOKEN")
    discord_guild_id: int = Field(..., alias="DISCORD_GUILD_ID")
    discord_channel_id: int = Field(..., alias="DISCORD_CHANNEL_ID")

    # LLM provider keys — only the one matching `llm_provider` is required
    anthropic_api_key: str | None = Field(None, alias="ANTHROPIC_API_KEY")
    openai_api_key: str | None = Field(None, alias="OPENAI_API_KEY")
    google_api_key: str | None = Field(None, alias="GOOGLE_API_KEY")

    # Behaviour
    schedule: str = Field("0 9 * * MON", alias="SCHEDULE")
    top_n: int = Field(10, alias="TOP_N")
    lookback_days: int = Field(7, alias="LOOKBACK_DAYS")
    llm_provider: str = Field("anthropic", alias="LLM_PROVIDER")
    llm_model: str = Field(..., alias="LLM_MODEL")

    @field_validator("llm_provider")
    @classmethod
    def _known_provider(cls, v: str) -> str:
        if v not in PROVIDERS:
            raise ValueError(f"Unknown LLM_PROVIDER '{v}'. Use anthropic | openai | gemini.")
        return v

    @model_validator(mode="after")
    def _require_provider_key(self) -> Settings:
        self.key_for(self.llm_provider)  # raises if the selected provider's key is missing
        return self

    def key_for(self, provider: str) -> str:
        mapping = {
            "anthropic": self.anthropic_api_key,
            "openai": self.openai_api_key,
            "gemini": self.google_api_key,
        }
        key = mapping.get(provider)
        if not key:
            raise ValueError(
                f"LLM provider '{provider}' selected but its API key env var is unset. "
                f"Set the matching key in .env (see .env.example)."
            )
        return key


class Feed(BaseModel):
    url: str
    tags: list[str] = []


def _require_config_dir() -> None:
    if not CONFIG_DIR.exists():
        raise SystemExit(
            "config/ not found. Run `uv run main.py --init` first, then edit the files."
        )


def load_feeds() -> list[Feed]:
    _require_config_dir()
    try:
        raw = yaml.safe_load(FEEDS_PATH.read_text(encoding="utf-8")) or {}
        return [Feed.model_validate(f) for f in raw.get("feeds", [])]
    except (ValidationError, yaml.YAMLError) as e:
        raise SystemExit(f"Malformed config/feeds.yaml:\n{e}") from e


def save_feeds(feeds: list[Feed]) -> None:
    data = {"feeds": [{"url": f.url, "tags": f.tags} for f in feeds]}
    FEEDS_PATH.write_text(
        yaml.safe_dump(data, sort_keys=False, allow_unicode=True), encoding="utf-8"
    )


def load_interests() -> str:
    _require_config_dir()
    return INTERESTS_PATH.read_text(encoding="utf-8")


def load_settings() -> Settings:
    try:
        return Settings()  # type: ignore[call-arg]
    except ValidationError as e:
        raise SystemExit(
            f"Missing/invalid settings (.env):\n{e}\n"
            f"Copy .env.example to .env and fill it in."
        ) from e


def validate_startup() -> Settings:
    """Load all settings and fail fast. Returns the validated Settings."""
    s = load_settings()
    logger.info(
        "Config OK — provider={} model={} top_n={} lookback={}d schedule='{}'",
        s.llm_provider,
        s.llm_model,
        s.top_n,
        s.lookback_days,
        s.schedule,
    )
    return s
