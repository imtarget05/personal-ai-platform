from pathlib import Path

from technews.db import connect, initialize, insert_article


def _article(url: str = "https://example.com/article") -> dict[str, object]:
    return {
        "source": "Example",
        "source_url": "https://example.com/feed.xml",
        "title": "A technology story",
        "url": url,
        "summary": "Summary",
        "published_at": "2026-06-20T01:00:00+00:00",
        "image_url": None,
        "image_path": None,
        "title_hash": "same-title-hash",
        "fetched_at": "2026-06-20T02:00:00+00:00",
    }


def test_insert_article_deduplicates_url(tmp_path: Path) -> None:
    db_path = tmp_path / "news.db"
    initialize(db_path)

    with connect(db_path) as connection:
        assert insert_article(connection, _article()) is True
        assert insert_article(connection, _article()) is False
        count = connection.execute("SELECT COUNT(*) FROM articles").fetchone()[0]

    assert count == 1


def test_insert_article_deduplicates_same_source_and_title(tmp_path: Path) -> None:
    db_path = tmp_path / "news.db"
    initialize(db_path)

    with connect(db_path) as connection:
        assert insert_article(connection, _article("https://example.com/first")) is True
        assert insert_article(connection, _article("https://example.com/second")) is False

