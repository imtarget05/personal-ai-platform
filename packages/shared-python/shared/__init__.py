"""Shared utilities for Personal AI Platform."""

from .config import Settings, get_settings
from .redis_client import RedisClient, get_redis
from .qdrant_client import QdrantClient, get_qdrant
from .db import Database, get_db
from .models import AgentResult, TaskStatus, TaskResult
from .logging_config import setup_logging
from .exceptions import PAPError, ConfigError, LLMError, RAGError

__all__ = [
    "Settings",
    "get_settings",
    "RedisClient",
    "get_redis",
    "QdrantClient",
    "get_qdrant",
    "Database",
    "get_db",
    "AgentResult",
    "TaskStatus",
    "TaskResult",
    "setup_logging",
    "PAPError",
    "ConfigError",
    "LLMError",
    "RAGError",
]
