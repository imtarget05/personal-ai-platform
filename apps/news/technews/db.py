from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any, Iterable


SCHEMA = """
CREATE TABLE IF NOT EXISTS articles (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source TEXT NOT NULL,
    source_url TEXT NOT NULL,
    title TEXT NOT NULL,
    url TEXT NOT NULL UNIQUE,
    summary TEXT NOT NULL DEFAULT '',
    published_at TEXT,
    image_url TEXT,
    image_path TEXT,
    title_hash TEXT NOT NULL,
    fetched_at TEXT NOT NULL,
    relevance_score INTEGER,
    category TEXT,
    UNIQUE(source, title_hash)
);

CREATE INDEX IF NOT EXISTS idx_articles_published_at
ON articles(published_at DESC);

CREATE INDEX IF NOT EXISTS idx_articles_source
ON articles(source);

CREATE TABLE IF NOT EXISTS crawl_runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    started_at TEXT NOT NULL,
    finished_at TEXT,
    status TEXT NOT NULL,
    sources_total INTEGER NOT NULL DEFAULT 0,
    sources_failed INTEGER NOT NULL DEFAULT 0,
    items_seen INTEGER NOT NULL DEFAULT 0,
    items_inserted INTEGER NOT NULL DEFAULT 0,
    images_downloaded INTEGER NOT NULL DEFAULT 0,
    error_summary TEXT NOT NULL DEFAULT ''
);
"""


def connect(db_path: Path | str) -> sqlite3.Connection:
    path = Path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path, timeout=30)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA journal_mode=WAL")
    connection.execute("PRAGMA foreign_keys=ON")
    connection.execute("PRAGMA busy_timeout=30000")
    return connection


def initialize(db_path: Path | str) -> None:
    with connect(db_path) as connection:
        connection.executescript(SCHEMA)
        # Migrate existing schema if necessary
        try:
            connection.execute("ALTER TABLE articles ADD COLUMN relevance_score INTEGER")
        except sqlite3.OperationalError:
            pass
        try:
            connection.execute("ALTER TABLE articles ADD COLUMN category TEXT")
        except sqlite3.OperationalError:
            pass


def insert_article(connection: sqlite3.Connection, article: dict[str, Any]) -> bool:
    # Set default values for missing keys to prevent KeyError
    art_dict = {
        "source": article.get("source"),
        "source_url": article.get("source_url"),
        "title": article.get("title"),
        "url": article.get("url"),
        "summary": article.get("summary", ""),
        "published_at": article.get("published_at"),
        "image_url": article.get("image_url"),
        "image_path": article.get("image_path"),
        "title_hash": article.get("title_hash"),
        "fetched_at": article.get("fetched_at"),
        "relevance_score": article.get("relevance_score"),
        "category": article.get("category"),
    }
    cursor = connection.execute(
        """
        INSERT OR IGNORE INTO articles (
            source, source_url, title, url, summary, published_at,
            image_url, image_path, title_hash, fetched_at, relevance_score, category
        ) VALUES (
            :source, :source_url, :title, :url, :summary, :published_at,
            :image_url, :image_path, :title_hash, :fetched_at, :relevance_score, :category
        )
        """,
        art_dict,
    )
    return cursor.rowcount == 1


def create_run(connection: sqlite3.Connection, started_at: str, sources_total: int) -> int:
    cursor = connection.execute(
        "INSERT INTO crawl_runs(started_at, status, sources_total) VALUES (?, 'running', ?)",
        (started_at, sources_total),
    )
    connection.commit()
    return int(cursor.lastrowid)


def finish_run(
    connection: sqlite3.Connection,
    run_id: int,
    *,
    finished_at: str,
    status: str,
    sources_failed: int,
    items_seen: int,
    items_inserted: int,
    images_downloaded: int,
    errors: Iterable[str],
) -> None:
    connection.execute(
        """
        UPDATE crawl_runs
        SET finished_at = ?, status = ?, sources_failed = ?, items_seen = ?,
            items_inserted = ?, images_downloaded = ?, error_summary = ?
        WHERE id = ?
        """,
        (
            finished_at,
            status,
            sources_failed,
            items_seen,
            items_inserted,
            images_downloaded,
            "\n".join(errors)[:8000],
            run_id,
        ),
    )
    connection.commit()

