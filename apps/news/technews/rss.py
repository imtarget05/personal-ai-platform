from __future__ import annotations

import calendar
import hashlib
import html
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from html.parser import HTMLParser
from typing import Any
from urllib.parse import urlsplit, urlunsplit

import feedparser

from .config import Source


_SPACE_RE = re.compile(r"\s+")
_SPACE_BEFORE_PUNCTUATION_RE = re.compile(r"\s+([,.;:!?])")


class _HTMLTextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.text_parts: list[str] = []
        self.first_image: str | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() == "img" and not self.first_image:
            values = dict(attrs)
            self.first_image = values.get("src") or values.get("data-src")

    def handle_data(self, data: str) -> None:
        self.text_parts.append(data)


@dataclass(frozen=True)
class FeedArticle:
    source: str
    source_url: str
    title: str
    url: str
    summary: str
    published_at: str | None
    image_url: str | None
    title_hash: str


def normalize_url(value: str) -> str:
    parts = urlsplit(value.strip())
    if parts.scheme not in {"http", "https"} or not parts.netloc:
        return ""
    clean_query = "&".join(
        field
        for field in parts.query.split("&")
        if field and not field.lower().startswith(("utm_", "fbclid=", "gclid="))
    )
    return urlunsplit((parts.scheme.lower(), parts.netloc.lower(), parts.path, clean_query, ""))


def _clean_html(value: str, limit: int = 1200) -> tuple[str, str | None]:
    parser = _HTMLTextExtractor()
    parser.feed(value or "")
    text = _SPACE_RE.sub(" ", html.unescape(" ".join(parser.text_parts))).strip()
    text = _SPACE_BEFORE_PUNCTUATION_RE.sub(r"\1", text)
    return text[:limit], normalize_url(parser.first_image or "") or None


def _entry_image(entry: Any, html_image: str | None) -> str | None:
    candidates: list[str] = []
    for field in ("media_content", "media_thumbnail"):
        for media in entry.get(field, []) or []:
            if isinstance(media, dict) and media.get("url"):
                candidates.append(str(media["url"]))
    for enclosure in entry.get("enclosures", []) or []:
        if isinstance(enclosure, dict) and enclosure.get("href"):
            candidates.append(str(enclosure["href"]))
    if html_image:
        candidates.append(html_image)
    for candidate in candidates:
        normalized = normalize_url(candidate)
        if normalized:
            return normalized
    return None


def _entry_time(entry: Any) -> str | None:
    parsed = entry.get("published_parsed") or entry.get("updated_parsed")
    if parsed:
        timestamp = calendar.timegm(parsed)
        return datetime.fromtimestamp(timestamp, tz=timezone.utc).isoformat()
    return None


def title_fingerprint(title: str) -> str:
    normalized = _SPACE_RE.sub(" ", title.casefold()).strip()
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def parse_feed(content: bytes, source: Source) -> list[FeedArticle]:
    parsed = feedparser.parse(content)
    if parsed.bozo and not parsed.entries:
        raise ValueError(f"Invalid RSS/Atom response: {parsed.get('bozo_exception')}")

    articles: list[FeedArticle] = []
    for entry in parsed.entries[: source.max_items]:
        title, _ = _clean_html(str(entry.get("title", "")), limit=300)
        url = normalize_url(str(entry.get("link", "")))
        if not title or not url:
            continue
        raw_summary = str(entry.get("summary") or entry.get("description") or "")
        summary, html_image = _clean_html(raw_summary)
        content_image = None
        for content in entry.get("content", []) or []:
            if isinstance(content, dict) and content.get("value"):
                _, content_image = _clean_html(str(content["value"]))
                if content_image:
                    break
        articles.append(
            FeedArticle(
                source=source.name,
                source_url=source.feed_url,
                title=title,
                url=url,
                summary=summary,
                published_at=_entry_time(entry),
                image_url=_entry_image(entry, html_image or content_image),
                title_hash=title_fingerprint(title),
            )
        )
    return articles
