"""LLM ranking. Scores items 0-100 against interests.md, returns top N."""

from __future__ import annotations

import dspy
from loguru import logger
from pydantic import BaseModel

from .fetcher import NewsItem

# truncate summaries so the prompt stays bounded
_MAX_SUMMARY = 500


class ScoredItem(BaseModel):
    id: int
    score: int  # 0-100
    reason: str


class RankNews(dspy.Signature):
    """Score each news item 0-100 based on how well it matches the user's
    interests. Return one entry per item, echoing back its id."""

    interests: str = dspy.InputField(desc="the user's interests")
    items: list[dict] = dspy.InputField(desc="news items, each with id/title/summary")
    rankings: list[ScoredItem] = dspy.OutputField()


_rank = dspy.Predict(RankNews)


def rank(interests: str, items: list[NewsItem], top_n: int) -> list[NewsItem]:
    if not items:
        return []

    payload = [
        {"id": i, "title": it.title, "summary": it.summary[:_MAX_SUMMARY]}
        for i, it in enumerate(items)
    ]
    scored = _rank(interests=interests, items=payload).rankings

    for row in scored:
        if 0 <= row.id < len(items):
            items[row.id].score = int(row.score)
            items[row.id].reason = row.reason.strip()

    ranked = sorted(items, key=lambda it: it.score, reverse=True)[:top_n]
    logger.info("Ranked {} items, selected top {}", len(items), len(ranked))
    return ranked
