from datetime import datetime, timedelta, timezone

from bot.fetcher import _entry_datetime, _fetch_one
from settings import Feed

RSS = """<?xml version="1.0"?>
<rss version="2.0"><channel>
  <item>
    <title>Fresh item</title>
    <link>http://example.com/fresh</link>
    <description>desc</description>
    <pubDate>{fresh}</pubDate>
  </item>
  <item>
    <title>Old item</title>
    <link>http://example.com/old</link>
    <pubDate>{old}</pubDate>
  </item>
</channel></rss>
"""


def _rfc822(dt):
    return dt.strftime("%a, %d %b %Y %H:%M:%S +0000")


def test_entry_datetime_parses_published():
    import feedparser

    feed = feedparser.parse(RSS.format(fresh=_rfc822(datetime.now(timezone.utc)), old=_rfc822(datetime.now(timezone.utc))))
    assert _entry_datetime(feed.entries[0]) is not None


def test_fetch_one_filters_by_window(tmp_path):
    now = datetime.now(timezone.utc)
    xml = RSS.format(fresh=_rfc822(now - timedelta(days=1)), old=_rfc822(now - timedelta(days=30)))
    path = tmp_path / "feed.xml"
    path.write_text(xml)

    cutoff = now - timedelta(days=7)
    items = _fetch_one(Feed(url=str(path), tags=["dev"]), cutoff)

    assert [i.title for i in items] == ["Fresh item"]
    assert items[0].tags == ["dev"]
