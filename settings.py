"""Startup config loading and validation.

All settings live in `config/settings.yaml` (loaded into `AppConfig`).
Feeds and interests stay as their own content files under config/.

Everything fails fast with clear errors if required values are missing/malformed.
"""

from __future__ import annotations

from pathlib import Path

import yaml
from loguru import logger
from pydantic import BaseModel, ValidationError, field_validator

ROOT = Path(__file__).resolve().parent
CONFIG_DIR = ROOT / "config"
EXAMPLE_DIR = ROOT / "config.example"

FEEDS_PATH = CONFIG_DIR / "feeds.yaml"
INTERESTS_PATH = CONFIG_DIR / "interests.md"
SETTINGS_PATH = CONFIG_DIR / "settings.yaml"

PROVIDERS = {"anthropic", "openai", "gemini"}


class DiscordConfig(BaseModel):
    token: str
    guild_id: int
    channel_id: int


class LLMConfig(BaseModel):
    provider: str
    model: str
    anthropic_api_key: str | None = None
    openai_api_key: str | None = None
    google_api_key: str | None = None

    @field_validator("provider")
    @classmethod
    def _known_provider(cls, v: str) -> str:
        if v not in PROVIDERS:
            raise ValueError(f"Unknown llm.provider '{v}'. Use anthropic | openai | gemini.")
        return v

    def key(self) -> str:
        mapping = {
            "anthropic": self.anthropic_api_key,
            "openai": self.openai_api_key,
            "gemini": self.google_api_key,
        }
        key = mapping.get(self.provider)
        if not key:
            raise ValueError(
                f"LLM provider '{self.provider}' selected but its api key is unset. "
                f"Set llm.{self.provider}_api_key in config/settings.yaml."
            )
        return key


class AppConfig(BaseModel):
    schedule: str = "0 9 * * MON"
    top_n: int = 10
    # fetch window in days; if unset, derived from the schedule interval
    lookback_days: int | None = None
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


def load_config() -> AppConfig:
    _require_config_dir()
    try:
        raw = yaml.safe_load(SETTINGS_PATH.read_text(encoding="utf-8")) or {}
    except yaml.YAMLError as e:
        raise SystemExit(f"Malformed config/settings.yaml:\n{e}") from e
    try:
        cfg = AppConfig.model_validate(raw)
    except ValidationError as e:
        raise SystemExit(f"Invalid config/settings.yaml:\n{e}") from e
    cfg.llm.key()  # raises if the selected provider's key is missing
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


def validate_startup() -> AppConfig:
    """Load config and fail fast. Returns the validated AppConfig."""
    cfg = load_config()
    logger.info(
        "Config OK — provider={} model={} top_n={} schedule='{}'",
        cfg.llm.provider,
        cfg.llm.model,
        cfg.top_n,
        cfg.schedule,
    )
    return cfg
