"""RSS fetching & parsing. Time-window filtered; failures are logged and skipped."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from time import mktime

import feedparser
from loguru import logger

from settings import Feed


@dataclass
class NewsItem:
    title: str
    url: str
    rss_summary: str
    published: datetime
    tags: list[str] = field(default_factory=list)
    # filled in by the ranker
    score: int = 0
    reason: str = ""
    bot_summary: str = ""


def _entry_datetime(entry) -> datetime | None:
    for key in ("published_parsed", "updated_parsed"):
        t = entry.get(key)
        if t:
            return datetime.fromtimestamp(mktime(t), tz=timezone.utc)
    return None


def _fetch_one(feed: Feed, cutoff: datetime) -> list[NewsItem]:
    parsed = feedparser.parse(feed.url)
    if parsed.bozo and not parsed.entries:
        raise RuntimeError(getattr(parsed, "bozo_exception", "unknown parse error"))

    items: list[NewsItem] = []
    for entry in parsed.entries:
        published = _entry_datetime(entry)
        if published is None or published < cutoff:
            continue
        title = entry.get("title", "").strip()
        url = entry.get("link", "").strip()
        if not title or not url:
            continue
        summary = entry.get("summary", "") or entry.get("description", "")
        entry_tags = [t.get("term", "") for t in entry.get("tags", []) if t.get("term")]
        items.append(
            NewsItem(
                title=title,
                url=url,
                rss_summary=summary.strip(),
                published=published,
                tags=list(dict.fromkeys(feed.tags + entry_tags)),
            )
        )
    return items


def fetch_all(feeds: list[Feed], lookback: timedelta) -> list[NewsItem]:
    cutoff = datetime.now(timezone.utc) - lookback
    out: list[NewsItem] = []
    for feed in feeds:
        try:
            got = _fetch_one(feed, cutoff)
            logger.info("Feed {} -> {} items in window", feed.url, len(got))
            out.extend(got)
        except Exception as e:  # noqa: BLE001 — one bad feed must not kill the run
            logger.warning("Feed {} failed, skipping: {}", feed.url, e)
    logger.info("Fetched {} items total (lookback {})", len(out), lookback)
    return out
