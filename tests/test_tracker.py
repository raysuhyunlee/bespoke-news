import dspy

import bot.tracker as tracker
from bot.fetcher import NewsItem
from bot.tracker import _append_under, _ensure_sections, extract_keywords, record_reaction

from .conftest import now


def _stub_extract(monkeypatch, keywords: list[str]):
    called = {"hit": False}

    def fake(**_):
        called["hit"] = True
        return dspy.Prediction(keywords=keywords)

    monkeypatch.setattr(tracker, "_extract", fake)
    return called


def test_ensure_sections_adds_missing_headers():
    out = _ensure_sections("## Interests\n- AI\n")
    assert "## Learned Keywords" in out
    assert "### Positive" in out and "### Negative" in out


def test_append_under_inserts_after_header():
    text = "## Learned Keywords\n### Positive\n### Negative\n"
    out = _append_under(text, "### Positive", ["ros2"])
    pos, neg = out.split("### Negative")
    assert "- ros2" in pos
    assert "- ros2" not in neg


def test_extract_keywords_prefers_tags_without_llm(monkeypatch):
    item = NewsItem("t", "u", "s", now(), tags=["robotics", "ros2", "nav", "extra"])
    called = _stub_extract(monkeypatch, [])
    assert extract_keywords(item) == ["robotics", "ros2", "nav"]
    assert called["hit"] is False  # LLM not called when tags exist


def test_extract_keywords_falls_back_to_llm(monkeypatch):
    item = NewsItem("Crypto moon", "u", "s", now())
    _stub_extract(monkeypatch, ["crypto", "nft", "moon"])
    assert extract_keywords(item) == ["crypto", "nft", "moon"]


def test_record_reaction_writes_to_interests_file(tmp_path, monkeypatch):
    path = tmp_path / "interests.md"
    path.write_text("## Interests\n- AI\n")
    monkeypatch.setattr(tracker, "INTERESTS_PATH", path)

    item = NewsItem("t", "u", "s", now(), tags=["robotics"])
    learned = record_reaction(item, positive=True)

    assert learned == ["robotics"]
    text = path.read_text()
    assert "- robotics" in text.split("### Positive")[1].split("### Negative")[0]
    # dedupe: second identical reaction learns nothing
    assert record_reaction(item, positive=True) == []
