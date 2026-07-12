from __future__ import annotations

import hashlib
import ipaddress
import logging
import mimetypes
import re
import socket
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from .config import Settings
from .db import connect, create_run, finish_run, initialize, insert_article
from .rss import FeedArticle, parse_feed
from .llm import LLMTracer, RagasEvaluator


LOGGER = logging.getLogger(__name__)
ALLOWED_IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp", "image/gif"}


@dataclass
class CrawlResult:
    run_id: int
    status: str
    sources_total: int
    sources_failed: int
    items_seen: int
    items_inserted: int
    images_downloaded: int
    errors: list[str]


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def build_session(settings: Settings) -> requests.Session:
    retry = Retry(
        total=3,
        connect=3,
        read=3,
        backoff_factor=1,
        status_forcelist=(429, 500, 502, 503, 504),
        allowed_methods=frozenset({"GET"}),
        respect_retry_after_header=True,
    )
    session = requests.Session()
    session.headers.update({"User-Agent": settings.user_agent, "Accept": "application/rss+xml, application/atom+xml, application/xml, text/xml, */*;q=0.2"})
    session.mount("http://", HTTPAdapter(max_retries=retry))
    session.mount("https://", HTTPAdapter(max_retries=retry))
    return session


def _public_http_url(url: str) -> bool:
    parts = urlsplit(url)
    if parts.scheme not in {"http", "https"} or not parts.hostname:
        return False
    if parts.hostname.casefold() == "localhost":
        return False
    try:
        addresses = socket.getaddrinfo(parts.hostname, parts.port or 443, type=socket.SOCK_STREAM)
    except socket.gaierror:
        return False
    for address in addresses:
        ip = ipaddress.ip_address(address[4][0])
        if not ip.is_global:
            return False
    return True


def _extension(content_type: str, image_url: str) -> str:
    explicit = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp", "image/gif": ".gif"}
    return explicit.get(content_type) or mimetypes.guess_extension(content_type) or Path(urlsplit(image_url).path).suffix or ".img"


def download_image(
    session: requests.Session,
    article: FeedArticle,
    settings: Settings,
) -> str | None:
    if not article.image_url or not _public_http_url(article.image_url):
        return None
    response = session.get(
        article.image_url,
        timeout=settings.request_timeout_seconds,
        stream=True,
        allow_redirects=True,
        headers={"Accept": "image/*"},
    )
    response.raise_for_status()
    if not _public_http_url(response.url):
        return None

    content_type = response.headers.get("Content-Type", "").split(";", 1)[0].lower()
    if content_type not in ALLOWED_IMAGE_TYPES:
        return None
    declared_size = int(response.headers.get("Content-Length", "0") or 0)
    if declared_size > settings.max_image_bytes:
        return None

    data = bytearray()
    for chunk in response.iter_content(chunk_size=64 * 1024):
        data.extend(chunk)
        if len(data) > settings.max_image_bytes:
            return None
    if not data:
        return None

    settings.image_dir.mkdir(parents=True, exist_ok=True)
    filename = hashlib.sha256(article.url.encode("utf-8")).hexdigest() + _extension(content_type, article.image_url)
    destination = settings.image_dir / filename
    if not destination.exists():
        destination.write_bytes(data)
    return filename


def ai_summarize_and_filter(
    session: requests.Session,
    title: str,
    raw_summary: str,
    settings: Settings,
    tracer: LLMTracer | None = None,
) -> str:
    if not raw_summary or not raw_summary.strip():
        raw_summary = "Không có nội dung mô tả."
    
    # If tracer is available and enabled, use it
    if tracer and tracer.config.langfuse_enabled:
        summary = tracer.trace_summarize(session, title, raw_summary)
        if summary:
            return summary
    
    # Fallback to original logic
    clean_raw = re.sub(r"<[^>]*>", "", raw_summary).strip()
    
    system_prompt = (
        "Bạn là một biên tập viên tin tức công nghệ chuyên nghiệp. "
        "Nhiệm vụ của bạn là loại bỏ nội dung rác/nhiễu (quảng cáo, boilerplate, mã HTML) và "
        "tóm tắt nội dung thô thành một đoạn mô tả tiếng Việt ngắn gọn, súc tích (khoảng 2-3 câu, tối đa 80 từ). "
        "Chỉ trả về trực tiếp nội dung tóm tắt sạch, không giải thích hay thêm bớt gì khác."
    )
    
    prompt = f"Tiêu đề: {title}\nNội dung thô: {clean_raw}"
    
    try:
        LOGGER.info("Calling Ollama (%s) to summarize: %s", settings.ollama_model, title[:50])
        response = session.post(
            f"{settings.ollama_url.rstrip('/')}/api/generate",
            json={
                "model": settings.ollama_model,
                "prompt": prompt,
                "system": system_prompt,
                "stream": False,
                "options": {
                    "temperature": 0.0
                }
            },
            timeout=8.0
        )
        response.raise_for_status()
        result = response.json()
        summary = result.get("response", "").strip()
        if summary:
            return summary
    except Exception as exc:
        LOGGER.warning("Ollama summarization failed for '%s': %s. Falling back to raw summary.", title, exc)
    
    return raw_summary


def ai_evaluate_content(
    session: requests.Session,
    title: str,
    raw_summary: str,
    settings: Settings,
) -> tuple[int | None, str | None]:
    """Evaluate article relevance (0-5) and category using Ollama."""
    if not settings.ollama_enabled:
        return None, None

    relevance_score = 5
    category = "Other"
    clean_raw = re.sub(r"<[^>]*>", "", raw_summary).strip()
    text_content = f"Tiêu đề: {title}\nNội dung: {clean_raw}"

    # 1. Relevance scoring (0-5)
    relevance_system = (
        "Bạn là chuyên gia thẩm định thông tin. Hãy chấm điểm độ liên quan của tài liệu đối với chủ đề sau:\n"
        "Chủ đề: Công nghệ, Lập trình, AI, Phần mềm, Phần cứng, Cloud, Cybersecurity.\n\n"
        "Thang điểm: 0 đến 5.\n"
        "0: Hoàn toàn không liên quan\n"
        "1: Ít liên quan\n"
        "2: Liên quan trung bình\n"
        "3: Liên quan khá nhiều\n"
        "4: Rất liên quan\n"
        "5: Cực kỳ liên quan\n\n"
        "Chỉ trả về DUY NHẤT một con số điểm (ví dụ: 4), không giải thích gì thêm."
    )

    try:
        response = session.post(
            f"{settings.ollama_url.rstrip('/')}/api/generate",
            json={
                "model": settings.ollama_model,
                "prompt": text_content,
                "system": relevance_system,
                "stream": False,
                "options": {"temperature": 0.0}
            },
            timeout=8.0
        )
        response.raise_for_status()
        res_text = response.json().get("response", "").strip()
        match = re.search(r"\b([0-5])\b", res_text)
        if match:
            relevance_score = int(match.group(1))
    except Exception as exc:
        LOGGER.warning("Ollama relevance scoring failed for '%s': %s", title, exc)

    # 2. Classification
    classification_system = (
        "Bạn là bộ phân loại tài liệu. Hãy gán nhãn chủ đề cho văn bản.\n"
        "Danh sách nhãn: [AI, Software, Hardware, Security, Cloud, Business, Other]\n"
        "Chỉ trả về nhãn phù hợp nhất từ danh sách trên, không giải thích gì thêm."
    )

    try:
        response = session.post(
            f"{settings.ollama_url.rstrip('/')}/api/generate",
            json={
                "model": settings.ollama_model,
                "prompt": text_content,
                "system": classification_system,
                "stream": False,
                "options": {"temperature": 0.0}
            },
            timeout=8.0
        )
        response.raise_for_status()
        res_text = response.json().get("response", "").strip()
        labels = ["AI", "Software", "Hardware", "Security", "Cloud", "Business", "Other"]
        matched_label = "Other"
        for label in labels:
            if label.lower() in res_text.lower():
                matched_label = label
                break
        category = matched_label
    except Exception as exc:
        LOGGER.warning("Ollama classification failed for '%s': %s", title, exc)

    return relevance_score, category


def crawl(settings: Settings) -> CrawlResult:
    initialize(settings.db_path)
    enabled_sources = [source for source in settings.sources if source.enabled]
    session = build_session(settings)
    errors: list[str] = []
    totals = {"seen": 0, "inserted": 0, "images": 0, "failed": 0}

    # Initialize tracer if Langfuse is enabled
    tracer = LLMTracer(settings) if settings.langfuse_enabled else None

    with connect(settings.db_path) as connection:
        run_id = create_run(connection, _utc_now(), len(enabled_sources))
        for source in enabled_sources:
            try:
                LOGGER.info("Fetching %s from %s", source.name, source.feed_url)
                response = session.get(source.feed_url, timeout=settings.request_timeout_seconds)
                response.raise_for_status()
                articles = parse_feed(response.content, source)
                totals["seen"] += len(articles)
                for article in articles:
                    # Check if already exists in DB to prevent duplicate Ollama processing
                    exists = connection.execute("SELECT 1 FROM articles WHERE url = ?", (article.url,)).fetchone()
                    
                    summary_to_save = article.summary
                    relevance_score = None
                    category = None
                    if not exists and settings.ollama_enabled:
                        summary_to_save = ai_summarize_and_filter(session, article.title, article.summary, settings, tracer)
                        relevance_score, category = ai_evaluate_content(session, article.title, article.summary, settings)
                        
                    payload = asdict(article)
                    payload["summary"] = summary_to_save
                    payload.update({
                        "image_path": None,
                        "fetched_at": _utc_now(),
                        "relevance_score": relevance_score,
                        "category": category,
                    })
                    was_inserted = insert_article(connection, payload)
                    if was_inserted:
                        totals["inserted"] += 1
                    stored = connection.execute(
                        "SELECT image_path FROM articles WHERE url = ?",
                        (article.url,),
                    ).fetchone()
                    if article.image_url and stored and not stored["image_path"]:
                        try:
                            image_path = download_image(session, article, settings)
                            if image_path:
                                connection.execute(
                                    "UPDATE articles SET image_path = ? WHERE url = ?",
                                    (image_path, article.url),
                                )
                                totals["images"] += 1
                        except requests.RequestException as exc:
                            LOGGER.warning("Image failed for %s: %s", article.url, exc)
                connection.commit()
            except Exception as exc:  # Isolate each configured source.
                totals["failed"] += 1
                message = f"{source.name}: {type(exc).__name__}: {exc}"
                errors.append(message)
                LOGGER.exception("Source failed: %s", source.name)

        if not enabled_sources:
            status = "failed"
            errors.append("No enabled sources")
        elif totals["failed"] == 0:
            status = "success"
        elif totals["failed"] == len(enabled_sources):
            status = "failed"
        else:
            status = "partial"

        finish_run(
            connection,
            run_id,
            finished_at=_utc_now(),
            status=status,
            sources_failed=totals["failed"],
            items_seen=totals["seen"],
            items_inserted=totals["inserted"],
            images_downloaded=totals["images"],
            errors=errors,
        )
        # Ragas evaluation if enabled
        if settings.ragas_enabled:
            evaluator = RagasEvaluator(settings)
            rows = connection.execute("SELECT title, summary FROM articles").fetchall()
            questions = [row["title"] for row in rows]
            answers = [row["summary"] for row in rows]
            contexts = [[] for _ in rows]
            evaluator.evaluate_summaries(questions, answers, contexts)

    # Flush Langfuse events
    if tracer:
        tracer.flush()

    return CrawlResult(
        run_id=run_id,
        status=status,
        sources_total=len(enabled_sources),
        sources_failed=totals["failed"],
        items_seen=totals["seen"],
        items_inserted=totals["inserted"],
        images_downloaded=totals["images"],
        errors=errors,
    )
