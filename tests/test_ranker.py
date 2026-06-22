import dspy

import bot.ranker as ranker
from bot.fetcher import NewsItem
from bot.ranker import ScoredItem, rank

from .conftest import now


def _items():
    return [
        NewsItem("ROS2 nav tutorial", "http://a", "s", now()),
        NewsItem("Crypto moon", "http://b", "s", now()),
    ]


def _stub_rank(monkeypatch, scored: list[ScoredItem]):
    """Replace the module-level predictor with one returning a canned Prediction."""
    monkeypatch.setattr(ranker, "_rank", lambda **_: dspy.Prediction(rankings=scored))


def test_rank_sorts_and_selects_top_n(monkeypatch):
    _stub_rank(
        monkeypatch,
        [
            ScoredItem(id=0, score=90, reason="good"),
            ScoredItem(id=1, score=5, reason="meh"),
        ],
    )
    top = rank("interests", _items(), top_n=1)
    assert len(top) == 1
    assert top[0].title == "ROS2 nav tutorial"
    assert top[0].score == 90 and top[0].reason == "good"


def test_rank_empty_input_returns_empty():
    assert rank("interests", [], top_n=10) == []
