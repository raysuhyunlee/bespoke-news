"""LLM ranking. Scores items 0-100 against interests.md, returns top N."""

from __future__ import annotations

import json
import re

from loguru import logger

from llm.base import LLMClient

from .fetcher import NewsItem

SYSTEM_TMPL = """You are a news curator. Score each news item 0-100 based on the \
user's interests below. Respond ONLY with a JSON array. No preamble.

Interests:
{interests}"""

USER_TMPL = """Rank the following news items:
{items}

Expected output format:
[{{"id": 0, "score": 85, "reason": "Practical ROS2 tutorial"}}, ...]"""

# truncate summaries so the prompt stays bounded
_MAX_SUMMARY = 500


def _parse_json_array(text: str) -> list[dict]:
    # tolerate code fences / stray prose around the array
    match = re.search(r"\[.*\]", text, re.DOTALL)
    if not match:
        raise ValueError(f"No JSON array in LLM response: {text[:200]!r}")
    return json.loads(match.group(0))


def rank(client: LLMClient, interests: str, items: list[NewsItem], top_n: int) -> list[NewsItem]:
    if not items:
        return []

    payload = [
        {"id": i, "title": it.title, "summary": it.summary[:_MAX_SUMMARY]}
        for i, it in enumerate(items)
    ]
    system = SYSTEM_TMPL.format(interests=interests)
    user = USER_TMPL.format(items=json.dumps(payload, ensure_ascii=False))

    raw = client.complete(system, user)
    try:
        scored = _parse_json_array(raw)
    except (ValueError, json.JSONDecodeError) as e:
        logger.error("Failed to parse ranking response: {}", e)
        raise

    for row in scored:
        idx = row.get("id")
        if isinstance(idx, int) and 0 <= idx < len(items):
            items[idx].score = int(row.get("score", 0))
            items[idx].reason = str(row.get("reason", "")).strip()

    ranked = sorted(items, key=lambda it: it.score, reverse=True)[:top_n]
    logger.info("Ranked {} items, selected top {}", len(items), len(ranked))
    return ranked
