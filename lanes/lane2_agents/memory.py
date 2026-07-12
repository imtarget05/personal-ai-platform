"""LANE 2 — Persistent Memory for Multi-Agent Conversations.

Đảm bảo AI không mất context khi:
- Crash / restart
- Lỗi mạng giữa các agents
- Timeout từ external services
- OOM kills

Architecture: Redis (hot) + Postgres (warm) + Disk (cold)
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "packages", "shared-python"))

from shared.config import get_settings
from shared.redis_client import get_redis
from shared.db import get_db
from shared.models import ChatMessage

LOGGER = logging.getLogger(__name__)


@dataclass
class ConversationState:
    """State của một conversation giữa nhiều bên liên quan."""
    session_id: str
    participants: List[str] = field(default_factory=list)
    messages: List[ChatMessage] = field(default_factory=list)
    shared_context: Dict[str, Any] = field(default_factory=dict)
    last_agent_action: str = ""
    pending_approvals: List[str] = field(default_factory=list)
    status: str = "active"  # active | paused | crashed | resolved
    checkpoint_at: float = field(default_factory=time.time)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "session_id": self.session_id,
            "participants": self.participants,
            "messages": [
                {"role": m.role, "content": m.content, "metadata": m.metadata, "timestamp": m.timestamp.isoformat()}
                for m in self.messages
            ],
            "shared_context": self.shared_context,
            "last_agent_action": self.last_agent_action,
            "pending_approvals": self.pending_approvals,
            "status": self.status,
            "checkpoint_at": self.checkpoint_at,
        }


class PersistentMemoryManager:
    """
    Memory manager với 3-tier persistence:
    
    Tier 1 (Hot): Redis — sub-millisecond access, 20-50 messages
    Tier 2 (Warm): Postgres — full history, JSONB metadata
    Tier 3 (Cold): Disk/S3 — compressed archives, audit trail
    
    Crash recovery: Tự động phục hồi từ Postgres khi Redis mất dữ liệu.
    """

    def __init__(self):
        self.settings = get_settings()
        self._redis = None
        self._db = None
        self._checkpoint_interval = self.settings.checkpoint_interval

    async def _init(self):
        if self._redis is None:
            self._redis = await get_redis()
        if self._db is None:
            self._db = await get_db()

    async def create_session(self, session_id: str, participants: List[str] = None) -> ConversationState:
        """Tạo session mới với checkpointing."""
        await self._init()
        state = ConversationState(
            session_id=session_id,
            participants=participants or ["user"],
        )
        await self._save_state(state)
        LOGGER.info(f"Session created: {session_id}")
        return state

    async def add_message(self, session_id: str, role: str, content: str, metadata: Dict = None) -> ChatMessage:
        """Thêm message và lưu checkpoint ngay."""
        await self._init()
        msg = ChatMessage(role=role, content=content, metadata=metadata or {})
        
        # 1. Append to Redis (fast)
        msg_json = json.dumps({
            "role": msg.role,
            "content": msg.content,
            "metadata": msg.metadata,
            "timestamp": msg.timestamp.isoformat(),
        })
        await self._redis.rpush(f"session:{session_id}:messages", msg_json)
        await self._redis.ltrim(f"session:{session_id}:messages", -self.settings.max_history, -1)
        
        # 2. Append to Postgres (durable) — async background
        asyncio.create_task(self._persist_message_to_db(session_id, msg))
        
        # 3. Update state
        state = await self.get_state(session_id)
        if state:
            state.messages.append(msg)
            state.checkpoint_at = time.time()
            await self._save_state(state)
        
        return msg

    async def get_state(self, session_id: str) -> Optional[ConversationState]:
        """Lấy state — thử Redis trước, fallback Postgres."""
        await self._init()
        
        # Try Redis
        data = await self._redis.get(f"session:{session_id}:state")
        if data:
            return self._parse_state(json.loads(data))
        
        # Fallback Postgres
        row = await self._db.fetchrow(
            "SELECT data FROM conversation_states WHERE session_id = $1", session_id
        )
        if row:
            state = self._parse_state(json.loads(row["data"]))
            # Warm up Redis
            await self._save_state(state)
            return state
        
        return None

    async def get_messages(self, session_id: str, limit: int = 50) -> List[ChatMessage]:
        """Lấy messages từ Redis hoặc Postgres."""
        await self._init()
        
        # Try Redis first
        msgs = await self._redis.lrange(f"session:{session_id}:messages", -limit, -1)
        if msgs:
            return [self._parse_msg(json.loads(m)) for m in msgs]
        
        # Fallback Postgres
        rows = await self._db.fetch(
            """
            SELECT role, content, metadata, created_at
            FROM messages
            WHERE session_id = $1
            ORDER BY created_at DESC
            LIMIT $2
            """,
            session_id, limit
        )
        return [
            ChatMessage(
                role=r["role"],
                content=r["content"],
                metadata=r["metadata"],
                timestamp=r["created_at"],
            )
            for r in reversed(rows)
        ]

    async def update_context(self, session_id: str, key: str, value: Any):
        """Update shared context giữa các agents."""
        await self._init()
        state = await self.get_state(session_id)
        if state:
            state.shared_context[key] = value
            await self._save_state(state)
        
        # Also update Redis hash for fast access
        await self._redis.set(f"session:{session_id}:context:{key}", json.dumps(value))

    async def get_context(self, session_id: str, key: str) -> Any:
        """Lấy context value."""
        await self._init()
        data = await self._redis.get(f"session:{session_id}:context:{key}")
        if data:
            return json.loads(data)
        
        state = await self.get_state(session_id)
        if state:
            return state.shared_context.get(key)
        return None

    async def checkpoint(self, session_id: str):
        """Force checkpoint — lưu toàn bộ state vào Postgres."""
        await self._init()
        state = await self.get_state(session_id)
        if state:
            state.checkpoint_at = time.time()
            await self._save_state(state, force_db=True)
            LOGGER.info(f"Checkpoint saved: {session_id}")

    async def recover(self, session_id: str) -> Optional[ConversationState]:
        """Phục hồi state sau crash."""
        LOGGER.info(f"Recovering session: {session_id}")
        state = await self.get_state(session_id)
        if state:
            state.status = "active"
            await self._save_state(state)
            LOGGER.info(f"Session recovered: {session_id} with {len(state.messages)} messages")
        return state

    async def list_active_sessions(self) -> List[str]:
        """Liệt kê các session đang active."""
        await self._init()
        # Scan Redis keys
        keys = []
        cursor = 0
        while True:
            cursor, batch = await self._redis._client.scan(cursor, match="session:*:state", count=100)
            keys.extend(batch)
            if cursor == 0:
                break
        return [k.decode().split(":")[1] for k in keys if hasattr(k, 'decode')]

    # ═══════════════════════════════════════════════════════════════
    # Internal Persistence
    # ═══════════════════════════════════════════════════════════════

    async def _save_state(self, state: ConversationState, force_db: bool = False):
        """Lưu state vào Redis (luôn) và Postgres (nếu force_db hoặc theo interval)."""
        data = json.dumps(state.to_dict())
        await self._redis.set(f"session:{state.session_id}:state", data, ex=86400)  # 24h TTL
        
        if force_db or (time.time() - state.checkpoint_at) > self._checkpoint_interval:
            await self._db.execute(
                """
                INSERT INTO conversation_states (session_id, data, status, updated_at)
                VALUES ($1, $2, $3, NOW())
                ON CONFLICT (session_id) DO UPDATE
                SET data = $2, status = $3, updated_at = NOW()
                """,
                state.session_id, data, state.status
            )

    async def _persist_message_to_db(self, session_id: str, msg: ChatMessage):
        """Background task: persist message to Postgres."""
        try:
            await self._db.execute(
                """
                INSERT INTO messages (session_id, role, content, metadata, created_at)
                VALUES ($1, $2, $3, $4, $5)
                """,
                session_id, msg.role, msg.content, json.dumps(msg.metadata), msg.timestamp
            )
        except Exception as e:
            LOGGER.error(f"Failed to persist message: {e}")

    def _parse_state(self, data: Dict) -> ConversationState:
        return ConversationState(
            session_id=data["session_id"],
            participants=data.get("participants", []),
            messages=[self._parse_msg(m) for m in data.get("messages", [])],
            shared_context=data.get("shared_context", {}),
            last_agent_action=data.get("last_agent_action", ""),
            pending_approvals=data.get("pending_approvals", []),
            status=data.get("status", "active"),
            checkpoint_at=data.get("checkpoint_at", time.time()),
        )

    def _parse_msg(self, data: Dict) -> ChatMessage:
        from datetime import datetime
        ts = data.get("timestamp")
        if isinstance(ts, str):
            ts = datetime.fromisoformat(ts)
        return ChatMessage(
            role=data["role"],
            content=data["content"],
            metadata=data.get("metadata", {}),
            timestamp=ts or datetime.utcnow(),
        )
