from technews.config import Source
from technews.rss import normalize_url, parse_feed


RSS = b"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:media="http://search.yahoo.com/mrss/">
  <channel>
    <title>Example Tech</title>
    <item>
      <title><![CDATA[ New &amp; useful AI chip ]]></title>
      <link>https://example.com/ai-chip?utm_source=rss&amp;item=1</link>
      <description><![CDATA[<p>A short <b>summary</b>.</p><img src="https://cdn.example.com/a.jpg">]]></description>
      <media:content url="https://cdn.example.com/hero.webp" type="image/webp" />
      <pubDate>Fri, 20 Jun 2026 01:30:00 GMT</pubDate>
    </item>
  </channel>
</rss>
"""


def test_parse_feed_extracts_clean_article() -> None:
    source = Source("Example", "https://example.com/rss", max_items=10)
    articles = parse_feed(RSS, source)

    assert len(articles) == 1
    article = articles[0]
    assert article.title == "New & useful AI chip"
    assert article.url == "https://example.com/ai-chip?item=1"
    assert article.summary == "A short summary."
    assert article.image_url == "https://cdn.example.com/hero.webp"
    assert article.published_at == "2026-06-20T01:30:00+00:00"


def test_normalize_url_rejects_non_http_and_removes_tracking() -> None:
    assert normalize_url("javascript:alert(1)") == ""
    assert normalize_url("https://EXAMPLE.com/a?fbclid=x&ok=1#section") == "https://example.com/a?ok=1"


def test_parse_feed_extracts_image_from_atom_content() -> None:
    atom = b"""<?xml version="1.0" encoding="UTF-8"?>
    <feed xmlns="http://www.w3.org/2005/Atom">
      <title>Example</title>
      <entry>
        <title>Content image</title>
        <link href="https://example.com/content-image" />
        <content type="html">&lt;figure&gt;&lt;img src="https://cdn.example.com/content.jpg"&gt;&lt;/figure&gt;</content>
      </entry>
    </feed>"""
    article = parse_feed(atom, Source("Example", "https://example.com/atom"))[0]

    assert article.image_url == "https://cdn.example.com/content.jpg"
