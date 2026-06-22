"""Reaction -> interest learning.

👍 appends keywords to `### Positive`, 👎 to `### Negative`, under the
`## Learned Keywords` section of config/interests.md. Keyword source is the
item's feed/entry tags when present, else LLM extraction.
"""

from __future__ import annotations

import re
import threading

import dspy
from loguru import logger

from settings import INTERESTS_PATH

from .fetcher import NewsItem

THUMBS_UP = "👍"
THUMBS_DOWN = "👎"


class ExtractKeywords(dspy.Signature):
    """Extract 3 concise topic keywords from a news title."""

    title: str = dspy.InputField()
    keywords: list[str] = dspy.OutputField()


_extract = dspy.Predict(ExtractKeywords)

# serialize interests.md read-modify-write across concurrent reaction events
_file_lock = threading.Lock()


def extract_keywords(item: NewsItem) -> list[str]:
    if item.tags:
        return item.tags[:3]
    try:
        kws = [str(k).strip() for k in _extract(title=item.title).keywords if str(k).strip()]
        return kws[:3]
    except Exception as e:  # noqa: BLE001
        logger.warning("Keyword extraction failed for {!r}: {}", item.title, e)
    return []


def _ensure_sections(text: str) -> str:
    if "## Learned Keywords" not in text:
        text = text.rstrip() + "\n\n## Learned Keywords\n"
    if "### Positive" not in text:
        text = text.rstrip() + "\n### Positive\n"
    if "### Negative" not in text:
        text = text.rstrip() + "\n### Negative\n"
    return text


def _append_under(text: str, header: str, keywords: list[str]) -> str:
    """Insert keyword bullets right after the given `### header` line."""
    lines = text.splitlines()
    out: list[str] = []
    inserted = False
    for line in lines:
        out.append(line)
        if not inserted and line.strip() == header:
            for kw in keywords:
                out.append(f"- {kw}")
            inserted = True
    return "\n".join(out) + "\n"


def record_reaction(item: NewsItem, positive: bool) -> list[str]:
    keywords = extract_keywords(item)
    if not keywords:
        logger.info("No keywords for {!r}, nothing learned", item.title)
        return []

    header = "### Positive" if positive else "### Negative"
    with _file_lock:
        text = _ensure_sections(INTERESTS_PATH.read_text(encoding="utf-8"))
        # dedupe against existing bullets anywhere in the file
        existing = set(re.findall(r"^- (.+)$", text, re.MULTILINE))
        new = [k for k in keywords if k not in existing]
        if not new:
            logger.info("Keywords {} already present, skipping", keywords)
            return []
        text = _append_under(text, header, new)
        INTERESTS_PATH.write_text(text, encoding="utf-8")

    logger.info("Learned {} -> {}", "positive" if positive else "negative", new)
    return new
