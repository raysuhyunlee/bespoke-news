from bot.fetcher import NewsItem
from bot.ranker import _parse_json_array, rank

from .conftest import FakeLLM, now


def _items():
    return [
        NewsItem("ROS2 nav tutorial", "http://a", "s", now()),
        NewsItem("Crypto moon", "http://b", "s", now()),
    ]


def test_parse_json_array_tolerates_code_fence():
    out = _parse_json_array('```json\n[{"id": 0, "score": 90}]\n```')
    assert out == [{"id": 0, "score": 90}]


def test_rank_sorts_and_selects_top_n():
    llm = FakeLLM('[{"id":0,"score":90,"reason":"good"},{"id":1,"score":5,"reason":"meh"}]')
    top = rank(llm, "interests", _items(), top_n=1)
    assert len(top) == 1
    assert top[0].title == "ROS2 nav tutorial"
    assert top[0].score == 90 and top[0].reason == "good"


def test_rank_empty_input_returns_empty():
    assert rank(FakeLLM(), "interests", [], top_n=10) == []
