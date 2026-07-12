"""LANE 3 — MCP Host: Multi-Context Protocol for Cross-Agent Communication.

Đảm bảo các agents giao tiếp với nhau không bị mất context khi có sự cố.
"""

from __future__ import annotations

import asyncio
import json
import logging
import uuid
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "packages", "shared-python"))

from shared.config import get_settings
from shared.redis_client import get_redis
from shared.db import get_db

LOGGER = logging.getLogger(__name__)


@dataclass
class MCPMessage:
    """Message trong MCP protocol."""
    id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    from_agent: str = ""
    to_agent: str = ""
    action: str = ""  # "request" | "response" | "delegate" | "notify"
    payload: Dict[str, Any] = field(default_factory=dict)
    context: Dict[str, Any] = field(default_factory=dict)
    timestamp: float = field(default_factory=lambda: asyncio.get_event_loop().time() if asyncio.get_event_loop().is_running() else 0)
    status: str = "pending"  # pending | delivered | processing | completed | failed

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "from_agent": self.from_agent,
            "to_agent": self.to_agent,
            "action": self.action,
            "payload": self.payload,
            "context": self.context,
            "timestamp": self.timestamp,
            "status": self.status,
        }


class MCPHost:
    """
    MCP Host quản lý communication giữa các agents.
    
    Features:
    - Message queue với Redis (persistent)
    - Dead letter queue cho messages failed
    - Retry với exponential backoff
    - Context propagation giữa các agents
    - Circuit breaker cho failing agents
    """

    def __init__(self):
        self.settings = get_settings()
        self._redis = None
        self._db = None
        self._handlers: Dict[str, Callable] = {}
        self._circuit_breakers: Dict[str, Dict] = {}

    async def _init(self):
        if self._redis is None:
            self._redis = await get_redis()
        if self._db is None:
            self._db = await get_db()

    def register_handler(self, agent_name: str, handler: Callable):
        """Đăng ký handler cho một agent."""
        self._handlers[agent_name] = handler
        LOGGER.info(f"Handler registered: {agent_name}")

    async def send(self, msg: MCPMessage) -> str:
        """Gửi message tới agent đích."""
        await self._init()
        
        # Check circuit breaker
        if self._is_circuit_open(msg.to_agent):
            LOGGER.warning(f"Circuit breaker open for {msg.to_agent}. Message queued for retry.")
            msg.status = "queued"
            await self._enqueue_dlq(msg)
            return msg.id
        
        # Persist message
        await self._persist_message(msg)
        
        # Add to recipient's queue
        await self._redis.rpush(
            f"mcp:queue:{msg.to_agent}",
            json.dumps(msg.to_dict())
        )
        
        # Also publish for real-time notification
        await self._redis.publish(
            f"mcp:channel:{msg.to_agent}",
            json.dumps({"id": msg.id, "from": msg.from_agent, "action": msg.action})
        )
        
        msg.status = "delivered"
        await self._persist_message(msg)
        LOGGER.info(f"MCP message sent: {msg.id} {msg.from_agent} -> {msg.to_agent}")
        return msg.id

    async def receive(self, agent_name: str, timeout: float = 5.0) -> Optional[MCPMessage]:
        """Nhận message từ queue."""
        await self._init()
        
        # Try immediate pop
        data = await self._redis.lpop(f"mcp:queue:{agent_name}")
        if data:
            msg = self._parse_message(json.loads(data))
            msg.status = "processing"
            await self._persist_message(msg)
            return msg
        
        # Wait with blocking pop (if Redis supports it)
        # Fallback: poll with sleep
        start = asyncio.get_event_loop().time()
        while asyncio.get_event_loop().time() - start < timeout:
            data = await self._redis.lpop(f"mcp:queue:{agent_name}")
            if data:
                msg = self._parse_message(json.loads(data))
                msg.status = "processing"
                await self._persist_message(msg)
                return msg
            await asyncio.sleep(0.1)
        
        return None

    async def respond(self, original_msg: MCPMessage, payload: Dict[str, Any], success: bool = True):
        """Gửi response về agent gốc."""
        response = MCPMessage(
            from_agent=original_msg.to_agent,
            to_agent=original_msg.from_agent,
            action="response",
            payload={"success": success, "data": payload, "original_id": original_msg.id},
            context=original_msg.context,  # Propagate context back
        )
        await self.send(response)

    async def delegate(self, from_agent: str, to_agent: str, task: str, context: Dict = None) -> str:
        """Delegate task từ agent này sang agent khác."""
        msg = MCPMessage(
            from_agent=from_agent,
            to_agent=to_agent,
            action="delegate",
            payload={"task": task},
            context=context or {},
        )
        return await self.send(msg)

    async def process_queue(self, agent_name: str):
        """Process tất cả messages trong queue của agent."""
        await self._init()
        while True:
            msg = await self.receive(agent_name, timeout=1.0)
            if msg is None:
                break
            
            handler = self._handlers.get(agent_name)
            if handler:
                try:
                    result = await handler(msg)
                    await self.respond(msg, result, success=True)
                except Exception as e:
                    LOGGER.error(f"Handler error for {agent_name}: {e}")
                    await self._handle_failure(msg, str(e))
            else:
                LOGGER.warning(f"No handler for {agent_name}, message {msg.id} queued")
                await self._enqueue_dlq(msg)

    async def get_conversation_context(self, session_id: str) -> Dict[str, Any]:
        """Lấy shared context của một conversation."""
        await self._init()
        data = await self._redis.get(f"mcp:context:{session_id}")
        if data:
            return json.loads(data)
        return {}

    async def update_conversation_context(self, session_id: str, updates: Dict[str, Any]):
        """Update shared context."""
        await self._init()
        current = await self.get_conversation_context(session_id)
        current.update(updates)
        await self._redis.set(f"mcp:context:{session_id}", json.dumps(current))
        
        # Also persist to DB
        await self._db.execute(
            """
            INSERT INTO mcp_contexts (session_id, context, updated_at)
            VALUES ($1, $2, NOW())
            ON CONFLICT (session_id) DO UPDATE
            SET context = $2, updated_at = NOW()
            """,
            session_id, json.dumps(current)
        )

    async def recover_stalled_messages(self):
        """Phục hồi các messages bị kẹt sau crash."""
        await self._init()
        # Find messages with status "processing" for > 5 minutes
        rows = await self._db.fetch(
            """
            SELECT id, data FROM mcp_messages
            WHERE status = 'processing' AND updated_at < NOW() - INTERVAL '5 minutes'
            """
        )
        for row in rows:
            msg = self._parse_message(json.loads(row["data"]))
            LOGGER.info(f"Recovering stalled message: {msg.id}")
            msg.status = "pending"
            await self._enqueue_dlq(msg)
            await self._db.execute(
                "UPDATE mcp_messages SET status = 'recovered' WHERE id = $1",
                msg.id
            )

    # ═══════════════════════════════════════════════════════════════
    # Internal
    # ═══════════════════════════════════════════════════════════════

    async def _persist_message(self, msg: MCPMessage):
        """Lưu message vào Postgres."""
        await self._db.execute(
            """
            INSERT INTO mcp_messages (id, from_agent, to_agent, action, payload, context, status, created_at, updated_at)
            VALUES ($1, $2, $3, $4, $5, $6, $7, NOW(), NOW())
            ON CONFLICT (id) DO UPDATE
            SET status = $7, payload = $5, updated_at = NOW()
            """,
            msg.id, msg.from_agent, msg.to_agent, msg.action,
            json.dumps(msg.payload), json.dumps(msg.context), msg.status
        )

    async def _enqueue_dlq(self, msg: MCPMessage):
        """Thêm vào dead letter queue."""
        await self._redis.rpush(
            "mcp:dlq",
            json.dumps(msg.to_dict())
        )

    def _is_circuit_open(self, agent_name: str) -> bool:
        """Check circuit breaker."""
        cb = self._circuit_breakers.get(agent_name, {"failures": 0, "last_failure": 0})
        if cb["failures"] >= 5:
            if time.time() - cb["last_failure"] < 300:  # 5 min cooldown
                return True
            else:
                # Reset circuit
                self._circuit_breakers[agent_name] = {"failures": 0, "last_failure": 0}
        return False

    async def _handle_failure(self, msg: MCPMessage, error: str):
        """Xử lý failure với retry logic."""
        # Update circuit breaker
        cb = self._circuit_breakers.get(msg.to_agent, {"failures": 0, "last_failure": 0})
        cb["failures"] += 1
        cb["last_failure"] = time.time()
        self._circuit_breakers[msg.to_agent] = cb
        
        # Retry with backoff
        retry_count = msg.payload.get("retry_count", 0)
        if retry_count < 3:
            msg.payload["retry_count"] = retry_count + 1
            msg.status = "pending"
            await asyncio.sleep(2 ** retry_count)  # Exponential backoff
            await self.send(msg)
        else:
            msg.status = "failed"
            await self._enqueue_dlq(msg)
            await self._persist_message(msg)

    def _parse_message(self, data: Dict) -> MCPMessage:
        return MCPMessage(
            id=data["id"],
            from_agent=data["from_agent"],
            to_agent=data["to_agent"],
            action=data["action"],
            payload=data.get("payload", {}),
            context=data.get("context", {}),
            timestamp=data.get("timestamp", 0),
            status=data.get("status", "pending"),
        )
