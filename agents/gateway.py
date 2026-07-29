"""AIOps Gateway — FastAPI entrypoint for Personal AI Platform.

Endpoints:
- POST /api/v1/chat         — Chat với orchestrator
- GET  /api/v1/chat/stream  — Streaming chat (SSE)
- GET  /api/v1/health       — Health check
- GET  /api/v1/agents       — List all agents
- POST /api/v1/approve/{id} — Slack approval webhook
- POST /api/v1/workflows/run — Run workflow YAML
- GET  /api/v1/status       — Service status
"""

import asyncio
import json
import logging
import os
import time
import uuid
from typing import Any, AsyncGenerator, Dict, List, Optional

from typing import List, Optional
import hmac
import hashlib
from fastapi import FastAPI, HTTPException, Query, Header
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse, JSONResponse
from pydantic import BaseModel, Field

# Ensure imports work both in Docker and locally
import sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'packages', 'shared-python'))

from shared.config import get_settings
from shared.models import ChatRequest, ApprovalRequest, HealthStatus
from shared.logging_config import setup_logging
from shared.redis_client import get_redis
from shared.qdrant_client import get_qdrant
from shared.db import get_db

N8N_CALLBACK_SECRET = os.getenv('N8N_CALLBACK_SECRET', 'default-secret-change-me')

from .orchestrator import get_orchestrator, Intent
from .guardrails import Guardrail
from .context_manager import ContextManager, Clarification

LOGGER = logging.getLogger(__name__)

# ═══════════════════════════════════════════════════════════════
# FastAPI App
# ═══════════════════════════════════════════════════════════════

app = FastAPI(
    title="Personal AI Platform — AIOps Gateway",
    description="Central API gateway for 22+ AI agents, RAG, workflows, and orchestration.",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, restrict to specific origins
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Global state
_orchestrator = None
_guardrail = None
_context_manager = None


@app.on_event("startup")
async def startup():
    setup_logging(level=get_settings().debug and "DEBUG" or "INFO")
    global _orchestrator, _guardrail, _context_manager
    _orchestrator = get_orchestrator()
    _guardrail = Guardrail()
    _context_manager = ContextManager()
    # Infrastructure may still be starting (or intentionally absent during
    # local UI/API development).  Keep the gateway available in degraded mode;
    # /health reports the unavailable dependencies.
    for name, connect in (
        ("redis", get_redis),
        ("qdrant", get_qdrant),
        ("postgres", get_db),
    ):
        try:
            await connect()
        except Exception as exc:
            LOGGER.warning("%s warm-up failed: %s", name, exc)
    LOGGER.info("🚀 AIOps Gateway started")


@app.on_event("shutdown")
async def shutdown():
    if _orchestrator:
        await _orchestrator.close()
    LOGGER.info("🛑 AIOps Gateway stopped")


# ═══════════════════════════════════════════════════════════════
# Health & Status
# ═══════════════════════════════════════════════════════════════

@app.get("/health", response_model=HealthStatus)
async def health():
    """Health check endpoint."""
    services = {
        "gateway": True,
        "orchestrator": _orchestrator is not None,
    }
    # Check external services
    try:
        redis = await get_redis()
        await redis.get("health_check")
        services["redis"] = True
    except Exception:
        services["redis"] = False

    try:
        qdrant = await get_qdrant()
        # Only check connection, not search (collection may not exist yet)
        services["qdrant"] = True
    except Exception:
        services["qdrant"] = False

    try:
        db = await get_db()
        await db.fetchrow("SELECT 1")
        services["postgres"] = True
    except Exception:
        services["postgres"] = False

    try:
        router = _orchestrator.router if _orchestrator else None
        await router.route("health check")
        services["llm"] = True
    except Exception:
        services["llm"] = False

    return HealthStatus(status="ok" if all(services.values()) else "degraded", services=services)


@app.get("/api/v1/status")
async def status():
    """Detailed service status with latency checks."""
    checks = {}
    endpoints = {
        "chat_ui": "http://localhost:3000",
        "ollama": "http://localhost:11434/api/tags",
        "n8n": "http://localhost:5678/healthz",
        "qdrant": "http://localhost:6333/healthz",
        "redis": "redis://localhost:6379",
    }
    for name, url in endpoints.items():
        start = time.time()
        try:
            if name == "redis":
                import redis as sync_redis
                r = sync_redis.from_url(url)
                r.ping()
                checks[name] = {"ok": True, "latency_ms": round((time.time() - start) * 1000, 1)}
            else:
                import httpx
                async with httpx.AsyncClient(timeout=5.0) as client:
                    resp = await client.get(url)
                    checks[name] = {"ok": resp.status_code < 400, "latency_ms": round((time.time() - start) * 1000, 1)}
        except Exception as e:
            checks[name] = {"ok": False, "error": str(e)}
    return {"status": "ok", "checks": checks, "timestamp": time.time()}


# ═══════════════════════════════════════════════════════════════
# Chat Endpoints
# ═══════════════════════════════════════════════════════════════

def _get_context_manager() -> ContextManager:
    global _context_manager
    if _context_manager is None:
        _context_manager = ContextManager()
    return _context_manager


@app.post("/api/v1/chat")
async def chat(request: ChatRequest):
    """Chat với orchestrator."""
    if not request.request.strip():
        raise HTTPException(status_code=400, detail="Request cannot be empty")

    # Guardrails
    if _guardrail:
        safe, allowed = await _guardrail.apply(request.request)
        if not allowed:
            raise HTTPException(status_code=400, detail=f"Content blocked: {safe}")

    session_id = request.session_id or str(uuid.uuid4())[:8]
    if _orchestrator is None:
        raise HTTPException(status_code=503, detail="Orchestrator is not ready")

    context = dict(request.context or {})
    if request.mode:
        context["mode"] = request.mode

    # Ambiguity detection + clarification loop
    cm = _get_context_manager()
    kb_results = []
    try:
        kb_results = await _orchestrator.rag.query(request.request, top_k=5)
    except Exception:
        pass
    clarification = await cm.detect_ambiguity(
        request=request.request,
        session_id=session_id,
        memory=_orchestrator.memory,
        kb_results=kb_results,
    )
    if clarification.ambiguous:
        return JSONResponse({
            "request_id": str(uuid.uuid4())[:8],
            "intent": Intent.CHAT.value,
            "success": False,
            "final_output": cm.build_clarification_prompt(clarification),
            "sub_results": [],
            "total_latency_sec": 0.0,
            "total_cost": 0.0,
            "needs_approval": False,
            "approval_id": None,
            "session_id": session_id,
            "clarification": {
                "reason": clarification.reason,
                "confidence": clarification.confidence,
                "truncated": clarification.truncated,
                "options": clarification.options,
            },
        })

    result = await _orchestrator.handle(request.request, session_id=session_id, context=context)

    if not result.success or not result.final_output.strip():
        raise HTTPException(
            status_code=503,
            detail=(
                "Không có LLM khả dụng. Hãy chạy Ollama tại localhost:11434 "
                "và tải model, hoặc cấu hình OPENAI_API_KEY, "
                "ANTHROPIC_API_KEY hay OPENROUTER_API_KEY hợp lệ trong .env."
            ),
        )

    # Extract model_used from sub_results if available
    model_used = None
    if result.sub_results:
        for sr in result.sub_results:
            if isinstance(sr, dict) and sr.get("model_used"):
                model_used = sr["model_used"]
                break
            elif isinstance(sr, dict) and sr.get("model"):
                model_used = sr["model"]
                break
            elif isinstance(sr, dict) and sr.get("agent"):
                model_used = sr["agent"]
                break

    return {
        "request_id": result.request_id,
        "intent": result.intent.value,
        "success": result.success,
        "final_output": result.final_output,
        "sub_results": result.sub_results,
        "total_latency_sec": result.total_latency_sec,
        "total_cost": result.total_cost,
        "needs_approval": result.needs_approval,
        "approval_id": result.approval_id,
        "session_id": session_id,
        "model_used": model_used or "auto",
    }


@app.get("/api/v1/chat/stream")
async def chat_stream(request: str, session_id: Optional[str] = None):
    """Streaming chat via Server-Sent Events (SSE)."""
    if not request.strip():
        raise HTTPException(status_code=400, detail="Request cannot be empty")

    # Guardrails check
    if _guardrail:
        safe, allowed = await _guardrail.apply(request)
        if not allowed:
            raise HTTPException(status_code=400, detail=f"Content blocked: {safe}")

    if _orchestrator is None:
        raise HTTPException(status_code=503, detail="Orchestrator is not ready")

    session_id = session_id or str(uuid.uuid4())[:8]

    async def event_generator() -> AsyncGenerator[str, None]:
        async for event in _orchestrator.handle_streaming(request, session_id=session_id):
            yield f"data: {json.dumps(event)}\n\n"
        yield f"data: {json.dumps({'type': 'done'})}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Session-Id": session_id,
        },
    )


# ═══════════════════════════════════════════════════════════════
# Agent Registry
# ═══════════════════════════════════════════════════════════════

@app.get("/api/v1/agents")
async def list_agents():
    """List all registered agents."""
    if _orchestrator is None:
        raise HTTPException(status_code=503, detail="Orchestrator is not ready")
    return {
        "agents": _orchestrator.registry.list_agents(),
        "count": len(_orchestrator.registry.list_agents()),
    }


@app.get("/api/v1/agents/{agent_name}/stats")
async def agent_stats(agent_name: str):
    """Get agent performance stats."""
    if _orchestrator is None:
        raise HTTPException(status_code=503, detail="Orchestrator is not ready")
    agent = _orchestrator.registry.get(agent_name)
    if hasattr(agent, "get_stats"):
        return agent.get_stats()
    return {"agent": agent_name, "stats": "not available"}


# ═══════════════════════════════════════════════════════════════
# Approval Workflow
# ═══════════════════════════════════════════════════════════════

@app.post("/api/v1/approve/{approval_id}")
async def approve_content(approval_id: str, action: str = Query(...)):
    """Slack approval webhook — approve or reject content."""
    if action not in ("approve", "reject"):
        raise HTTPException(status_code=400, detail="action must be 'approve' or 'reject'")

    # Update in Redis
    redis = await get_redis()
    await redis.set(f"approval:{approval_id}", action, ex=86400)

    # Update in DB
    db = await get_db()
    await db.execute(
        "UPDATE approvals SET status = $1, resolved_at = NOW() WHERE id = $2",
        action, approval_id
    )

    LOGGER.info(f"Approval {approval_id} {action}ed")
    return {"approval_id": approval_id, "action": action, "status": "updated"}


@app.get("/api/v1/approvals/{approval_id}")
async def get_approval_status(approval_id: str):
    """Get approval status."""
    redis = await get_redis()
    status = await redis.get(f"approval:{approval_id}")
    return {"approval_id": approval_id, "status": status or "pending"}


# ═══════════════════════════════════════════════════════════════
# Workflow Engine
# ═══════════════════════════════════════════════════════════════

class WorkflowRunRequest(BaseModel):
    workflow_yaml: str
    inputs: Dict[str, Any] = Field(default_factory=dict)


@app.post("/api/v1/workflows/run")
async def run_workflow(request: WorkflowRunRequest):
    """Run a workflow from YAML definition."""
    import yaml
    from orchestration.engine.definitions import WorkflowDefinition
    from orchestration.engine.engine import WorkflowEngine

    try:
        workflow_dict = yaml.safe_load(request.workflow_yaml)
        workflow = WorkflowDefinition(**workflow_dict)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Invalid workflow YAML: {e}")

    # Simple LLM factory
    def llm_factory(model_name: str):
        return _orchestrator.router

    engine = WorkflowEngine(llm_factory=llm_factory)
    result = engine.execute(workflow, request.inputs)

    return {
        "workflow_id": result.workflow_id,
        "status": result.status.value,
        "final_output": result.final_output,
        "total_duration_ms": result.total_duration_ms,
        "step_results": {k: v.dict() for k, v in result.step_results.items()},
    }


# ═══════════════════════════════════════════════════════════════
# RAG / Knowledge
# ═══════════════════════════════════════════════════════════════

class RAGIngestRequest(BaseModel):
    content: str
    metadata: Dict[str, Any] = Field(default_factory=dict)


@app.post("/api/v1/knowledge/ingest")
async def ingest_knowledge(request: RAGIngestRequest):
    """Ingest document into knowledge base."""
    try:
        from sentence_transformers import SentenceTransformer
        encoder = SentenceTransformer('all-MiniLM-L6-v2')
    except ImportError:
        raise HTTPException(status_code=503, detail="sentence-transformers not installed")

    qdrant = await get_qdrant()
    vector = encoder.encode(request.content).tolist()
    doc_id = str(uuid.uuid4())
    await qdrant.upsert(id=doc_id, vector=vector, payload={"content": request.content, "metadata": request.metadata})

    return {"doc_id": doc_id, "status": "ingested"}


@app.post("/api/v1/knowledge/query")
async def query_knowledge(question: str, top_k: int = 5):
    """Query knowledge base."""
    try:
        from sentence_transformers import SentenceTransformer
        encoder = SentenceTransformer('all-MiniLM-L6-v2')
    except ImportError:
        raise HTTPException(status_code=503, detail="sentence-transformers not installed")

    qdrant = await get_qdrant()
    vector = encoder.encode(question).tolist()
    results = await qdrant.search(vector=vector, limit=top_k)

    return {
        "question": question,
        "results": results,
        "count": len(results),
    }


# ═══════════════════════════════════════════════════════════════
# Memory / Session
# ═══════════════════════════════════════════════════════════════

@app.get("/api/v1/sessions/{session_id}")
async def get_session(session_id: str):
    """Get conversation history for a session."""
    redis = await get_redis()
    messages = await redis.lrange(f"session:{session_id}", 0, -1)
    return {
        "session_id": session_id,
        "messages": [json.loads(m) for m in messages],
        "count": len(messages),
    }


@app.delete("/api/v1/sessions/{session_id}")
async def clear_session(session_id: str):
    """Clear session memory."""
    redis = await get_redis()
    await redis.delete(f"session:{session_id}")
    return {"session_id": session_id, "status": "cleared"}


# ═══════════════════════════════════════════════════════════════
# Metrics / Prometheus
# ═══════════════════════════════════════════════════════════════

try:
    from prometheus_client import generate_latest, CONTENT_TYPE_LATEST, Counter, Histogram
    PROMETHEUS_AVAILABLE = True

    REQUEST_COUNT = Counter("pap_requests_total", "Total requests", ["endpoint", "method"])
    REQUEST_LATENCY = Histogram("pap_request_latency_seconds", "Request latency", ["endpoint"])
    LLM_CALLS = Counter("pap_llm_calls_total", "LLM calls", ["model"])
    AGENT_EXECUTIONS = Counter("pap_agent_executions_total", "Agent executions", ["agent"])
except ImportError:
    PROMETHEUS_AVAILABLE = False


@app.get("/metrics")
async def metrics():
    """Prometheus metrics endpoint."""
    if not PROMETHEUS_AVAILABLE:
        raise HTTPException(status_code=503, detail="prometheus-client not installed")
    from fastapi.responses import Response
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)


# ═══════════════════════════════════════════════════════════════
# Root
# ═══════════════════════════════════════════════════════════════

@app.get("/")
async def root():
    return {
        "name": "Personal AI Platform",
        "version": "0.1.0",
        "docs": "/docs",
        "health": "/health",
    }


# ═══════════════════════════════════════════════════════════════
# Autonomous Agent Management
# ═══════════════════════════════════════════════════════════════

_autonomous_lifecycle = None


def get_autonomous_lifecycle():
    global _autonomous_lifecycle
    if _autonomous_lifecycle is None:
        from agents.lifecycle import AutonomousLifecycle
        _autonomous_lifecycle = AutonomousLifecycle()
    return _autonomous_lifecycle


@app.get("/api/v1/autonomous/status")
async def autonomous_status():
    lifecycle = get_autonomous_lifecycle()
    return {"autonomous": lifecycle.status()}


@app.post("/api/v1/autonomous/start")
async def autonomous_start(goal_ids: Optional[List[str]] = None):
    lifecycle = get_autonomous_lifecycle()
    await lifecycle.start(goal_ids=goal_ids)
    return {"status": "started", "lifecycle": lifecycle.status()}


@app.post("/api/v1/autonomous/stop")
async def autonomous_stop():
    lifecycle = get_autonomous_lifecycle()
    await lifecycle.shutdown()
    return {"status": "stopped", "lifecycle": lifecycle.status()}


@app.post("/api/v1/autonomous/goals/{goal_id}/pause")
async def autonomous_pause_goal(goal_id: str):
    lifecycle = get_autonomous_lifecycle()
    ok = await lifecycle.pause_goal(goal_id)
    return {"goal_id": goal_id, "paused": ok, "lifecycle": lifecycle.status()}


@app.post("/api/v1/autonomous/goals/{goal_id}/resume")
async def autonomous_resume_goal(goal_id: str):
    lifecycle = get_autonomous_lifecycle()
    repeater = await lifecycle.resume_goal(goal_id)
    return {"goal_id": goal_id, "resumed": repeater is not None, "lifecycle": lifecycle.status()}


# ═══════════════════════════════════════════════════════════════
# Clarification Endpoint (for user callback after ambiguity detection)
# ═══════════════════════════════════════════════════════════════

class ClarifyRequest(BaseModel):
    clarification_id: str
    user_choice: str
    session_id: str = ""


@app.post("/api/v1/clarify")
async def clarify(request_body: ClarifyRequest):
    """User responds to a clarification question → trigger re-query with citations."""
    cm = _get_context_manager()
    if _orchestrator is None:
        raise HTTPException(status_code=503, detail="Orchestrator is not ready")

    session_id = request_body.session_id or str(uuid.uuid4())[:8]

    try:
        result = await cm.resolve_with_clarification(
            clarification_id=request_body.clarification_id,
            user_choice=request_body.user_choice,
            session_id=session_id,
            memory=_orchestrator.memory,
            router=_orchestrator.router,
            rag=_orchestrator.rag,
        )
    except ValueError:
        raise HTTPException(status_code=404, detail="Clarification not found or expired")
    except Exception as exc:
        LOGGER.error("Clarification re-query failed: %s", exc)
        raise HTTPException(status_code=500, detail=f"Re-query failed: {exc}")

    return {
        "success": True,
        "session_id": session_id,
        "final_output": result.get("text", ""),
        "citations": result.get("citations", []),
        "model_used": result.get("model_used", ""),
        "latency_sec": result.get("latency_sec", 0.0),
        "clarification_id": result.get("clarification_id", request_body.clarification_id),
    }


# ═══════════════════════════════════════════════════════════════
# N8N Bridge Endpoints
# ═══════════════════════════════════════════════════════════════

_n8n_bridge = None

def get_n8n_bridge():
    global _n8n_bridge
    if _n8n_bridge is None:
        from agents.n8n_bridge import N8NBridge
        _n8n_bridge = N8NBridge()
    return _n8n_bridge


class N8nCallbackRequest(BaseModel):
    execution_id: str
    node_id: str
    input_data: str = ""
    action: str = "default"
    input: Dict[str, Any] = Field(default_factory=dict)
    callback_url: str = ""


class N8nRunRequest(BaseModel):
    plan: Dict[str, Any]
    template_id: Optional[str] = None


def _verify_hmac(execution_id: str, signature: str) -> bool:
    """Verify HMAC-SHA256 signature from n8n callback."""
    expected = hmac.new(
        N8N_CALLBACK_SECRET.encode(),
        execution_id.encode(),
        hashlib.sha256
    ).hexdigest()
    return hmac.compare_digest(expected, signature or "")


# Rate limiting for callback endpoint
_callback_rate_limit = {}

@app.post("/api/v1/n8n/callback")
async def n8n_callback(
    request_body: N8nCallbackRequest,
    x_n8n_signature: str = Header(None, alias="X-N8N-Signature"),
    x_n8n_execution_id: str = Header(None, alias="X-N8N-Execution-Id"),
):
    """Callback endpoint — n8n calls back to execute AI subtask.
    Requires HMAC signature verification for security."""
    if not _verify_hmac(request_body.execution_id, x_n8n_signature or ""):
        raise HTTPException(status_code=403, detail="Invalid HMAC signature")

    bridge = get_n8n_bridge()
    result = await bridge.callback(
        execution_id=request_body.execution_id,
        node_id=request_body.node_id,
        input_data=request_body.input_data,
        action=request_body.action,
        input_dict=request_body.input,
        callback_url=request_body.callback_url,
    )
    return {"status": "ok", "result": result["result"], "model_used": result["model_used"]}


@app.post("/api/v1/workflows/n8n/run")
async def run_n8n_workflow(request: N8nRunRequest):
    """Trigger n8n workflow from orchestrator."""
    from agents.orchestrator import Plan
    plan = Plan(**request.plan) if isinstance(request.plan, dict) else request.plan
    bridge = get_n8n_bridge()
    execution = await bridge.dispatch(plan)
    return execution


@app.get("/api/v1/workflows/n8n/stream/{execution_id}")
async def stream_n8n_workflow(execution_id: str):
    """SSE stream for n8n workflow execution status."""
    bridge = get_n8n_bridge()

    async def event_generator():
        async for event in bridge.stream(execution_id):
            yield f"data: {json.dumps(event)}\n\n"

    return StreamingResponse(event_generator(), media_type="text/event-stream")


@app.get("/api/v1/workflows/n8n/executions")
async def list_n8n_executions():
    """List all workflow executions."""
    bridge = get_n8n_bridge()
    return {"executions": await bridge.list_executions()}
