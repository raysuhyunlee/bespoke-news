"""Startup config + env loading and validation.

Two layers:
  - `Env`        : secrets from .env (pydantic-settings BaseSettings)
  - `AppConfig`  : structured view of config/settings.yaml (pydantic models)

Both fail fast with clear errors if required values are missing/malformed.
"""

from __future__ import annotations

from pathlib import Path

import yaml
from loguru import logger
from pydantic import BaseModel, Field, ValidationError
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parent
CONFIG_DIR = ROOT / "config"
EXAMPLE_DIR = ROOT / "config.example"

FEEDS_PATH = CONFIG_DIR / "feeds.yaml"
INTERESTS_PATH = CONFIG_DIR / "interests.md"
SETTINGS_PATH = CONFIG_DIR / "settings.yaml"


class Env(BaseSettings):
    """Secrets loaded from .env / process env. Validated at startup."""

    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    discord_token: str = Field(..., alias="DISCORD_TOKEN")
    discord_guild_id: int = Field(..., alias="DISCORD_GUILD_ID")

    anthropic_api_key: str | None = Field(None, alias="ANTHROPIC_API_KEY")
    openai_api_key: str | None = Field(None, alias="OPENAI_API_KEY")
    google_api_key: str | None = Field(None, alias="GOOGLE_API_KEY")

    # overrides settings.yaml `schedule` when set
    schedule: str | None = Field(None, alias="SCHEDULE")

    def key_for(self, provider: str) -> str:
        mapping = {
            "anthropic": self.anthropic_api_key,
            "openai": self.openai_api_key,
            "gemini": self.google_api_key,
        }
        key = mapping.get(provider)
        if not key:
            raise RuntimeError(
                f"LLM provider '{provider}' selected but its API key env var is unset. "
                f"Set the matching key in .env (see .env.example)."
            )
        return key


class DiscordConfig(BaseModel):
    channel_id: int


class LLMConfig(BaseModel):
    provider: str
    model: str


class AppConfig(BaseModel):
    schedule: str
    top_n: int = 10
    lookback_days: int = 7
    discord: DiscordConfig
    llm: LLMConfig


class Feed(BaseModel):
    url: str
    tags: list[str] = []


def _require_config_dir() -> None:
    if not CONFIG_DIR.exists():
        raise SystemExit(
            "config/ not found. Run `uv run main.py --init` first, then edit the files."
        )


def load_app_config() -> AppConfig:
    _require_config_dir()
    try:
        raw = yaml.safe_load(SETTINGS_PATH.read_text(encoding="utf-8")) or {}
    except yaml.YAMLError as e:
        raise SystemExit(f"Malformed config/settings.yaml:\n{e}") from e

    if str(raw.get("discord", {}).get("channel_id")) == "YOUR_CHANNEL_ID":
        raise SystemExit("Set a real discord.channel_id in config/settings.yaml.")

    try:
        cfg = AppConfig.model_validate(raw)
    except ValidationError as e:
        raise SystemExit(f"Malformed config/settings.yaml:\n{e}") from e

    if cfg.llm.provider not in {"anthropic", "openai", "gemini"}:
        raise SystemExit(
            f"Unknown llm.provider '{cfg.llm.provider}'. Use anthropic | openai | gemini."
        )
    return cfg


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


def load_env() -> Env:
    try:
        return Env()  # type: ignore[call-arg]
    except ValidationError as e:
        raise SystemExit(
            f"Missing/invalid environment variables (.env):\n{e}\n"
            f"Copy .env.example to .env and fill it in."
        ) from e


def validate_startup() -> tuple[Env, AppConfig]:
    """Load everything and fail fast. Returns (env, config)."""
    env = load_env()
    cfg = load_app_config()
    if env.schedule:
        cfg.schedule = env.schedule
    env.key_for(cfg.llm.provider)  # raises if the selected provider's key is missing
    logger.info(
        "Config OK — provider={} model={} top_n={} lookback={}d schedule='{}'",
        cfg.llm.provider,
        cfg.llm.model,
        cfg.top_n,
        cfg.lookback_days,
        cfg.schedule,
    )
    return env, cfg
