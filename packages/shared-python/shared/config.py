"""Pydantic settings for Personal AI Platform."""

import os
from typing import Optional
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Central configuration — single source of truth.

    Reads from environment variables first (for Docker), then falls back
    to .env file, then to default values.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # ═══════════════════════════════════════════════════════════════
    # LLM
    # ═══════════════════════════════════════════════════════════════
    ollama_base_url: str = "http://localhost:11434"
    openai_api_key: Optional[str] = None
    anthropic_api_key: Optional[str] = None
    google_api_key: Optional[str] = None
    openrouter_api_key: Optional[str] = None
    groq_api_key: Optional[str] = None  # For GPT-OSS models

    # ═══════════════════════════════════════════════════════════════
    # Infrastructure
    # ═══════════════════════════════════════════════════════════════
    redis_url: str = "redis://localhost:6379"
    qdrant_url: str = "http://localhost:6333"
    database_url: str = "postgresql+asyncpg://pap:pap_secret@localhost:5432/pap_db"
    kafka_brokers: str = "localhost:9092"

    # ═══════════════════════════════════════════════════════════════
    # Auth & Security
    # ═══════════════════════════════════════════════════════════════
    api_secret_key: str = "dev-secret-key-change-in-prod"
    api_key_header: str = "x-api-key"

    # ═══════════════════════════════════════════════════════════════
    # Integrations
    # ═══════════════════════════════════════════════════════════════
    slack_webhook_url: Optional[str] = None
    n8n_user: str = "admin"
    n8n_password: str = "admin"
    n8n_url: str = "http://localhost:5678"

    # ═══════════════════════════════════════════════════════════════
    # Content Workflow
    # ═══════════════════════════════════════════════════════════════
    google_sheets_id: Optional[str] = None
    google_service_account_json: Optional[str] = None
    notion_token: Optional[str] = None
    notion_database_id: Optional[str] = None

    # ═══════════════════════════════════════════════════════════════
    # Observability
    # ═══════════════════════════════════════════════════════════════
    langfuse_public_key: Optional[str] = None
    langfuse_secret_key: Optional[str] = None
    langfuse_host: str = "https://cloud.langfuse.com"
    prometheus_url: Optional[str] = None

    # ═══════════════════════════════════════════════════════════════
    # News Crawler
    # ═══════════════════════════════════════════════════════════════
    news_db_path: str = "apps/news/data/news.db"

    # ═══════════════════════════════════════════════════════════════
    # Agent Settings
    # ═══════════════════════════════════════════════════════════════
    default_model: str = "qwen2.5:14b"
    quality_threshold: float = 0.7
    max_retries: int = 2
    max_history: int = 20

    # ═══════════════════════════════════════════════════════════════
    # Environment
    # ═══════════════════════════════════════════════════════════════
    environment: str = "development"
    debug: bool = False

    def is_production(self) -> bool:
        return self.environment.lower() == "production"


_settings: Optional[Settings] = None


def get_settings() -> Settings:
    global _settings
    if _settings is None:
        _settings = Settings()
    return _settings
