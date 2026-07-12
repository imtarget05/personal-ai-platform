"""Shared Pydantic models across the platform."""

from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class TaskStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    NEEDS_APPROVAL = "needs_approval"
    APPROVED = "approved"
    REJECTED = "rejected"


class AgentResult(BaseModel):
    """Standard output from any agent."""
    agent: str
    output: str = ""
    latency_sec: float = 0.0
    cost: float = 0.0
    model_used: str = ""
    attempts: int = 1
    evaluation: Dict[str, Any] = Field(default_factory=dict)
    success: bool = False
    metadata: Dict[str, Any] = Field(default_factory=dict)


class TaskResult(BaseModel):
    """Result of a single task in a workflow."""
    task_id: str
    agent: str
    status: TaskStatus
    output: str = ""
    latency_sec: float = 0.0
    cost: float = 0.0
    error: Optional[str] = None
    quality_score: float = 0.0


class ChatMessage(BaseModel):
    """Chat message for memory/conversation."""
    role: str  # "user", "assistant", "system"
    content: str
    metadata: Dict[str, Any] = Field(default_factory=dict)
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class ChatRequest(BaseModel):
    """Request body for chat endpoint."""
    request: str
    session_id: Optional[str] = None
    context: Optional[Dict[str, Any]] = None
    mode: Optional[str] = None


class ChatStreamEvent(BaseModel):
    """SSE event for streaming chat."""
    type: str  # "start", "intent", "plan", "task_start", "task_done", "final", "error"
    data: Dict[str, Any] = Field(default_factory=dict)


class HealthStatus(BaseModel):
    """Health check response."""
    status: str = "ok"
    services: Dict[str, bool] = Field(default_factory=dict)
    version: str = "0.1.0"
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class ApprovalRequest(BaseModel):
    """Slack approval webhook request."""
    approval_id: str
    action: str  # "approve" | "reject"
    reason: Optional[str] = None
