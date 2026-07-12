from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG_PATH = PROJECT_ROOT / "config" / "sources.json"
DEFAULT_DB_PATH = PROJECT_ROOT / "data" / "news.db"
DEFAULT_IMAGE_DIR = PROJECT_ROOT / "data" / "images"


@dataclass(frozen=True)
class Source:
    name: str
    feed_url: str
    enabled: bool = True
    max_items: int = 30


@dataclass(frozen=True)
class Settings:
    sources: tuple[Source, ...]
    db_path: Path
    image_dir: Path
    request_timeout_seconds: int = 20
    max_image_bytes: int = 8 * 1024 * 1024
    user_agent: str = "LocalTechNewsReader/1.0 (+personal-use RSS reader)"
    timezone_name: str = "Asia/Ho_Chi_Minh"
    ollama_enabled: bool = False
    ollama_url: str = "http://localhost:11434"
    ollama_model: str = "qwen2.5:3b"
    langfuse_enabled: bool = False
    langfuse_public_key: str = ""
    langfuse_secret_key: str = ""
    langfuse_host: str = "https://cloud.langfuse.com"
    ragas_enabled: bool = False


def _resolve_path(value: str | None, default: Path) -> Path:
    if not value:
        return default
    path = Path(value)
    return path if path.is_absolute() else PROJECT_ROOT / path


def load_settings(config_path: Path | str = DEFAULT_CONFIG_PATH) -> Settings:
    path = Path(config_path)
    if not path.is_absolute():
        path = PROJECT_ROOT / path
    raw: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))

    sources = []
    for item in raw.get("sources", []):
        name = str(item.get("name", "")).strip()
        feed_url = str(item.get("feed_url", "")).strip()
        if not name or not feed_url:
            raise ValueError("Each source must have non-empty name and feed_url values")
        sources.append(
            Source(
                name=name,
                feed_url=feed_url,
                enabled=bool(item.get("enabled", True)),
                max_items=max(1, min(int(item.get("max_items", 30)), 200)),
            )
        )

    if not sources:
        raise ValueError("At least one source must be configured")

    return Settings(
        sources=tuple(sources),
        db_path=_resolve_path(raw.get("db_path"), DEFAULT_DB_PATH),
        image_dir=_resolve_path(raw.get("image_dir"), DEFAULT_IMAGE_DIR),
        request_timeout_seconds=max(3, int(raw.get("request_timeout_seconds", 20))),
        max_image_bytes=max(1024, int(raw.get("max_image_bytes", 8 * 1024 * 1024))),
        user_agent=str(raw.get("user_agent") or "LocalTechNewsReader/1.0"),
        timezone_name=str(raw.get("timezone") or "Asia/Ho_Chi_Minh"),
        ollama_enabled=bool(raw.get("ollama_enabled", False)),
        ollama_url=str(raw.get("ollama_url") or "http://localhost:11434"),
        ollama_model=str(raw.get("ollama_model") or "qwen2.5:3b"),
        langfuse_enabled=bool(raw.get("langfuse_enabled", False)),
        langfuse_public_key=str(raw.get("langfuse_public_key") or ""),
        langfuse_secret_key=str(raw.get("langfuse_secret_key") or ""),
        langfuse_host=str(raw.get("langfuse_host") or "https://cloud.langfuse.com"),
        ragas_enabled=bool(raw.get("ragas_enabled", False)),
    )
