"""Async PostgreSQL database session manager."""

import logging
from typing import Any, Optional

try:
    import asyncpg
    ASYNCPG_AVAILABLE = True
except ImportError:
    ASYNCPG_AVAILABLE = False

from .config import get_settings

LOGGER = logging.getLogger(__name__)


class Database:
    """Async Postgres connection pool."""

    def __init__(self, dsn: str = None):
        raw_dsn = dsn or get_settings().database_url
        # asyncpg expects "postgresql://" not "postgresql+asyncpg://" (SQLAlchemy format)
        self.dsn = raw_dsn.replace("postgresql+asyncpg://", "postgresql://")
        self._pool: Optional[Any] = None

    async def connect(self):
        if not ASYNCPG_AVAILABLE:
            LOGGER.warning("asyncpg not installed. Running no-op fallback.")
            self._pool = _NoOpPool()
            return
        self._pool = await asyncpg.create_pool(self.dsn, min_size=2, max_size=10)
        LOGGER.info("Database pool connected.")

    async def disconnect(self):
        if self._pool and hasattr(self._pool, "close"):
            await self._pool.close()

    async def fetch(self, query: str, *args):
        if self._pool is None:
            await self.connect()
        return await self._pool.fetch(query, *args)

    async def fetchrow(self, query: str, *args):
        if self._pool is None:
            await self.connect()
        return await self._pool.fetchrow(query, *args)

    async def execute(self, query: str, *args):
        if self._pool is None:
            await self.connect()
        return await self._pool.execute(query, *args)

    async def init_schema(self):
        """Create tables if not exist."""
        if not ASYNCPG_AVAILABLE:
            return
        await self.execute(
            """
            CREATE TABLE IF NOT EXISTS sessions (
                id TEXT PRIMARY KEY,
                created_at TIMESTAMP DEFAULT NOW(),
                updated_at TIMESTAMP DEFAULT NOW()
            );
            CREATE TABLE IF NOT EXISTS messages (
                id SERIAL PRIMARY KEY,
                session_id TEXT REFERENCES sessions(id),
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                metadata JSONB DEFAULT '{}',
                created_at TIMESTAMP DEFAULT NOW()
            );
            CREATE TABLE IF NOT EXISTS tasks (
                id TEXT PRIMARY KEY,
                status TEXT NOT NULL DEFAULT 'pending',
                result JSONB DEFAULT '{}',
                created_at TIMESTAMP DEFAULT NOW(),
                updated_at TIMESTAMP DEFAULT NOW()
            );
            CREATE TABLE IF NOT EXISTS approvals (
                id TEXT PRIMARY KEY,
                task_id TEXT REFERENCES tasks(id),
                status TEXT NOT NULL DEFAULT 'pending',
                reason TEXT,
                created_at TIMESTAMP DEFAULT NOW(),
                resolved_at TIMESTAMP
            );
            -- RAG Persistence
            CREATE TABLE IF NOT EXISTS rag_checkpoints (
                session_id TEXT PRIMARY KEY,
                data JSONB NOT NULL,
                status TEXT NOT NULL DEFAULT 'running',
                created_at TIMESTAMP DEFAULT NOW(),
                updated_at TIMESTAMP DEFAULT NOW()
            );
            CREATE TABLE IF NOT EXISTS rag_history (
                id SERIAL PRIMARY KEY,
                session_id TEXT NOT NULL,
                query TEXT NOT NULL,
                answer TEXT NOT NULL,
                chunks_count INTEGER DEFAULT 0,
                score REAL DEFAULT 0,
                created_at TIMESTAMP DEFAULT NOW()
            );
            -- Conversation Memory Persistence
            CREATE TABLE IF NOT EXISTS conversation_states (
                session_id TEXT PRIMARY KEY,
                data JSONB NOT NULL,
                status TEXT NOT NULL DEFAULT 'active',
                created_at TIMESTAMP DEFAULT NOW(),
                updated_at TIMESTAMP DEFAULT NOW()
            );
            -- MCP Cross-Agent Communication
            CREATE TABLE IF NOT EXISTS mcp_messages (
                id TEXT PRIMARY KEY,
                from_agent TEXT NOT NULL,
                to_agent TEXT NOT NULL,
                action TEXT NOT NULL,
                payload JSONB DEFAULT '{}',
                context JSONB DEFAULT '{}',
                status TEXT NOT NULL DEFAULT 'pending',
                created_at TIMESTAMP DEFAULT NOW(),
                updated_at TIMESTAMP DEFAULT NOW()
            );
            CREATE TABLE IF NOT EXISTS mcp_contexts (
                session_id TEXT PRIMARY KEY,
                context JSONB DEFAULT '{}',
                updated_at TIMESTAMP DEFAULT NOW()
            );
            """
        )
        LOGGER.info("Database schema initialized with RAG, Memory, and MCP tables.")


class _NoOpPool:
    """No-op fallback when asyncpg is unavailable."""

    async def fetch(self, query, *args):
        return []

    async def fetchrow(self, query, *args):
        return None

    async def execute(self, query, *args):
        return "0"

    async def close(self):
        pass


_db: Optional[Database] = None


async def get_db() -> Database:
    global _db
    if _db is None:
        _db = Database()
        await _db.connect()
        await _db.init_schema()
    return _db
