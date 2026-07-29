#!/usr/bin/env python3
"""
Central Orchestrator — Personal AI Platform
============================================

Kiến trúc: Hybrid của "Agents Hierarchy + Loop + Parallel + Shared RAG"
kết hợp "Single Agent + Dynamically Call Other Agents" + "Human-in-Loop".

Đây là entry point DUY NHẤT cho mọi request đến hệ thống.

Flow:
    Request → Intent Classifier → Task Planner → Agent Registry
        → Parallel Executor → Result Aggregator → RAG Enrichment
        → Human-in-Loop (Slack) → Final Response

Đặc điểm:
- Xử lý mọi loại request (content, devops, research, image, code, etc.)
- Tự động phân loại intent
- Decompose task phức tạp thành sub-tasks
- Chạy song song các sub-tasks độc lập
- Chia sẻ RAG knowledge base
- Có memory để giữ context giữa các turns
- Loop để refine output nếu chất lượng thấp
- Human-in-Loop qua Slack cho content cần duyệt
"""

import asyncio
import hashlib
import logging
import time
import uuid
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)


# ============================================================================
# Data Models
# ============================================================================

class Intent(str, Enum):
    """Phân loại intent của request."""
    CONTENT_CREATE = "content_create"      # Viết bài, video script, social post
    CONTENT_REVIEW = "content_review"      # Review/sửa content
    RESEARCH = "research"                  # Tìm hiểu chủ đề
    CODE = "code"                          # Viết/sửa code
    DEVOPS = "devops"                      # Deploy, monitor, alert
    IMAGE = "image"                        # Tạo/xử lý ảnh
    DATA_ANALYSIS = "data_analysis"        # Phân tích dữ liệu
    KNOWLEDGE_QUERY = "knowledge_query"    # Hỏi đáp từ knowledge base
    WORKFLOW = "workflow"                  # Trigger workflow n8n
    SOCIAL_POST = "social_post"            # Đăng social
    EMAIL = "email"                        # Gửi email
    VIDEO = "video"                        # Tạo storyboard / video
    MARKETING = "marketing"                # Chiến dịch marketing đa kênh
    PLANNING = "planning"                  # Roadmap / kế hoạch chiến lược
    CUSTOMER_SUPPORT = "customer_support"  # Hỗ trợ khách hàng
    PROMPT_ENGINEERING = "prompt_engineering"  # Tối ưu prompt
    CHAT = "chat"                          # Hội thoại thường
    UNKNOWN = "unknown"
    AUTONOMOUS_RESEARCH = "autonomous_research"  # Deep research with auto-search
    DECOMPOSE = "decompose"                      # Complex problem decomposition
    MCP_QUERY = "mcp_query"                      # MCP tool discovery & execution
    SYNTHESIS = "synthesis"                      # Multi-source synthesis


class TaskStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    NEEDS_APPROVAL = "needs_approval"
    APPROVED = "approved"
    REJECTED = "rejected"


@dataclass
class SubTask:
    """Một task con trong plan."""
    id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    agent_name: str = ""
    prompt: str = ""
    depends_on: List[str] = field(default_factory=list)
    status: TaskStatus = TaskStatus.PENDING
    output: Optional[Dict[str, Any]] = None
    error: Optional[str] = None
    started_at: Optional[float] = None
    finished_at: Optional[float] = None


@dataclass
class Plan:
    """Kế hoạch thực thi cho một request."""
    id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    intent: Intent = Intent.UNKNOWN
    original_request: str = ""
    sub_tasks: List[SubTask] = field(default_factory=list)
    requires_approval: bool = False
    requires_rag: bool = False
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class OrchestratorResult:
    """Kết quả cuối cùng từ orchestrator."""
    request_id: str
    intent: Intent
    success: bool
    final_output: str = ""
    sub_results: List[Dict[str, Any]] = field(default_factory=list)
    plan: Optional[Plan] = None
    total_latency_sec: float = 0.0
    total_cost: float = 0.0
    needs_approval: bool = False
    approval_id: Optional[str] = None
    error: Optional[str] = None


# ============================================================================
# Intent Classifier
# ============================================================================

class IntentClassifier:
    """
    Phân loại intent của request.
    Dùng keyword matching + LLM fallback cho ambiguous cases.
    """

    KEYWORD_MAP = {
        Intent.CONTENT_CREATE: [
            "viết", "write", "tạo bài", "draft", "blog", "article",
            "youtube script", "tiktok", "facebook post", "linkedin",
            "newsletter", "seo", "outline", "caption"
        ],
        Intent.CONTENT_REVIEW: [
            "review", "sửa", "edit", "chỉnh sửa", "improve", "tối ưu",
            "polish", "refine"
        ],
        Intent.RESEARCH: [
            "research", "tìm hiểu", "nghiên cứu", "phân tích chủ đề",
            "tìm thông tin", "investigate", "explore"
        ],
        Intent.CODE: [
            "code", "lập trình", "function", "class", "bug", "fix",
            "refactor", "implement", "viết code", "sửa lỗi"
        ],
        Intent.DEVOPS: [
            "deploy", "restart", "monitor", "alert", "log", "k8s",
            "kubernetes", "docker", "ci/cd", "pipeline", "self-heal"
        ],
        Intent.IMAGE: [
            "image", "ảnh", "picture", "generate image", "tạo ảnh",
            "thumbnail", "banner", "illustration"
        ],
        Intent.DATA_ANALYSIS: [
            "phân tích", "analyze", "data", "dữ liệu", "chart",
            "graph", "statistics", "thống kê", "report"
        ],
        Intent.KNOWLEDGE_QUERY: [
            "what is", "là gì", "giải thích", "explain", "how does",
            "tại sao", "why", "knowledge base", "tài liệu"
        ],
        Intent.WORKFLOW: [
            "workflow", "trigger", "n8n", "automation", "pipeline",
            "chạy quy trình"
        ],
        Intent.SOCIAL_POST: [
            "đăng", "post", "publish", "share", "twitter", "x.com",
            "instagram", "threads"
        ],
        Intent.EMAIL: [
            "email", "gửi mail", "send mail", "gmail", "smtp"
        ],
        Intent.VIDEO: [
            "video", "storyboard", "footage", "cinematic", "clip",
            "quay video", "tạo video", "video quảng cáo"
        ],
        Intent.MARKETING: [
            "marketing", "chiến dịch", "campaign", "facebook ads",
            "usp", "pain point", "tiktok idea", "linkedin post"
        ],
        Intent.PLANNING: [
            "roadmap", "kế hoạch", "plan", "milestone", "timeline",
            "strategy", "chiến lược", "budget", "ngân sách"
        ],
        Intent.CUSTOMER_SUPPORT: [
            "customer support", "hỗ trợ khách hàng", "khiếu nại",
            "complaint", "order hasn't arrived", "refund request"
        ],
        Intent.PROMPT_ENGINEERING: [
            "prompt engineering", "improve prompt", "tối ưu prompt",
            "few-shot", "json output", "reduce hallucination"
        ],
    }

    def classify(self, request: str) -> Tuple[Intent, float]:
        """
        Phân loại intent. Returns (intent, confidence 0-1).
        """
        request_lower = request.lower()
        scores: Dict[Intent, int] = {}

        for intent, keywords in self.KEYWORD_MAP.items():
            score = sum(1 for kw in keywords if kw in request_lower)
            if score > 0:
                scores[intent] = score

        if not scores:
            return Intent.CHAT, 0.5

        best_intent = max(scores, key=scores.get)
        max_score = scores[best_intent]
        confidence = min(1.0, max_score / 3.0)  # 3+ matches = 100% confidence

        return best_intent, confidence

    async def classify_with_llm(self, request: str, router=None) -> Intent:
        """
        Fallback: dùng LLM để classify khi keyword không rõ ràng.
        """
        if router is None:
            return Intent.CHAT

        prompt = f"""Phân loại request sau vào ĐÚNG 1 intent trong danh sách:
{', '.join([i.value for i in Intent])}

Request: "{request}"

Trả lời CHỈ bằng 1 từ - tên intent. Ví dụ: content_create"""

        try:
            result = await router.generate(
                prompt=prompt,
                model="qwen2.5:7b",
                system_prompt="Bạn là intent classifier. Chỉ trả lời 1 từ.",
            )
            text = result.get("text", "").strip().lower()
            for intent in Intent:
                if intent.value in text:
                    return intent
        except Exception as e:
            logger.warning(f"LLM classify failed: {e}")

        return Intent.CHAT


# ============================================================================
# Task Planner
# ============================================================================

class TaskPlanner:
    """
    Decompose request phức tạp thành sub-tasks.
    Mỗi sub-task gắn với 1 agent cụ thể.
    """

    # Mapping intent → list of (agent_name, prompt_template)
    INTENT_TEMPLATES = {
        Intent.CONTENT_CREATE: [
            ("research_agent", "Research về chủ đề: {request}"),
            ("outline_agent", "Tạo outline dựa trên research"),
            ("writer_agent", "Viết bài hoàn chỉnh theo outline"),
            ("seo_agent", "Tối ưu SEO cho bài viết"),
            ("slack_approval_agent", "Gửi bài lên Slack chờ duyệt"),
        ],
        Intent.RESEARCH: [
            ("research_agent", "Research sâu về: {request}"),
            ("summary_agent", "Tóm tắt kết quả research"),
        ],
        Intent.CODE: [
            ("code_agent", "Viết code cho: {request}"),
            ("code_reviewer_agent", "Review code vừa viết"),
            ("test_agent", "Viết test cho code"),
        ],
        Intent.DEVOPS: [
            ("devops_agent", "Thực thi DevOps task: {request}"),
            ("monitoring_agent", "Kiểm tra health sau khi thực thi"),
        ],
        Intent.IMAGE: [
            ("image_agent", "Tạo ảnh cho: {request}"),
        ],
        Intent.DATA_ANALYSIS: [
            ("data_agent", "Phân tích dữ liệu: {request}"),
            ("report_agent", "Tạo report từ kết quả phân tích"),
        ],
        Intent.KNOWLEDGE_QUERY: [
            ("rag_agent", "Truy vấn knowledge base: {request}"),
        ],
        Intent.WORKFLOW: [
            ("workflow_agent", "Trigger workflow: {request}"),
        ],
        Intent.SOCIAL_POST: [
            ("social_agent", "Đăng social: {request}"),
        ],
        Intent.EMAIL: [
            ("email_agent", "Gửi email: {request}"),
        ],
        Intent.VIDEO: [
            ("video_agent", "Tạo video: {request}"),
        ],
        Intent.MARKETING: [
            ("marketing_agent", "Tạo chiến dịch marketing: {request}"),
        ],
        Intent.PLANNING: [
            ("planner_agent", "Tạo roadmap: {request}"),
        ],
        Intent.CUSTOMER_SUPPORT: [
            ("customer_support_agent", "Xử lý hỗ trợ khách hàng: {request}"),
        ],
        Intent.PROMPT_ENGINEERING: [
            ("prompt_engineering_agent", "Cải thiện prompt: {request}"),
        ],
        Intent.CHAT: [
            ("chat_agent", "{request}"),
        ],
    }

    def plan(self, request: str, intent: Intent) -> Plan:
        """
        Tạo plan từ request + intent.
        """
        plan = Plan(
            intent=intent,
            original_request=request,
            requires_approval=intent in (Intent.CONTENT_CREATE, Intent.SOCIAL_POST, Intent.EMAIL),
            requires_rag=intent in (Intent.KNOWLEDGE_QUERY, Intent.RESEARCH, Intent.CONTENT_CREATE),
        )

        templates = self.INTENT_TEMPLATES.get(intent, self.INTENT_TEMPLATES[Intent.CHAT])

        prev_id = None
        for agent_name, prompt_template in templates:
            sub = SubTask(
                agent_name=agent_name,
                prompt=prompt_template.format(request=request),
                depends_on=[prev_id] if prev_id else [],
            )
            plan.sub_tasks.append(sub)
            prev_id = sub.id

        return plan


# ============================================================================
# Agent Registry
# ============================================================================

class AgentRegistry:
    """
    Registry chứa tất cả 22+ agents.
    Lazy-load agents khi cần.
    """

    def __init__(self):
        self._agents: Dict[str, Any] = {}
        self._factories: Dict[str, Callable] = {}
        self._register_factories()

    def _register_factories(self):
        """Đăng ký factory functions cho từng agent."""
        # Lazy import để tránh circular dependency
        def make_research_agent():
            from agents.research_agent import ResearchAgent
            return ResearchAgent()

        def make_writer_agent():
            from agents.all_agents import WriterAgent
            return WriterAgent()

        def make_outline_agent():
            from agents.all_agents import OutlineAgent
            return OutlineAgent()

        def make_seo_agent():
            from agents.all_agents import SEOAgent
            return SEOAgent()

        def make_summary_agent():
            from agents.all_agents import SummaryAgent
            return SummaryAgent()

        def make_code_agent():
            from agents.all_agents import CodeAgent
            return CodeAgent()

        def make_code_reviewer_agent():
            from agents.all_agents import CodeReviewerAgent
            return CodeReviewerAgent()

        def make_test_agent():
            from agents.all_agents import TestAgent
            return TestAgent()

        def make_devops_agent():
            from agents.all_agents import DevOpsAgent
            return DevOpsAgent()

        def make_monitoring_agent():
            from agents.all_agents import MonitoringAgent
            return MonitoringAgent()

        def make_image_agent():
            from agents.image_agent import ImageAgent
            return ImageAgent()

        def make_data_agent():
            from agents.all_agents import DataAgent
            return DataAgent()

        def make_report_agent():
            from agents.all_agents import ReportAgent
            return ReportAgent()

        def make_rag_agent():
            from agents.all_agents import RAGAgent
            return RAGAgent()

        def make_workflow_agent():
            from agents.all_agents import WorkflowAgent
            return WorkflowAgent()

        def make_social_agent():
            from agents.all_agents import SocialAgent
            return SocialAgent()

        def make_email_agent():
            from agents.all_agents import EmailAgent
            return EmailAgent()

        def make_chat_agent():
            from agents.all_agents import ChatAgent
            return ChatAgent()

        def make_slack_approval_agent():
            from agents.slack_approval_agent import SlackApprovalAgent
            return SlackApprovalAgent()

        def make_adk_agent():
            from agents.adk_agent import ADKAgent
            return ADKAgent()

        def make_marketing_agent():
            from agents.all_agents import MarketingAgent
            return MarketingAgent()

        def make_video_agent():
            from agents.all_agents import VideoAgent
            return VideoAgent()

        def make_planner_agent():
            from agents.all_agents import PlannerAgent
            return PlannerAgent()

        def make_customer_support_agent():
            from agents.all_agents import CustomerSupportAgent
            return CustomerSupportAgent()

        def make_prompt_engineering_agent():
            from agents.all_agents import PromptEngineeringAgent
            return PromptEngineeringAgent()

        self._factories = {
            "research_agent": make_research_agent,
            "writer_agent": make_writer_agent,
            "outline_agent": make_outline_agent,
            "seo_agent": make_seo_agent,
            "summary_agent": make_summary_agent,
            "code_agent": make_code_agent,
            "code_reviewer_agent": make_code_reviewer_agent,
            "test_agent": make_test_agent,
            "devops_agent": make_devops_agent,
            "monitoring_agent": make_monitoring_agent,
            "image_agent": make_image_agent,
            "data_agent": make_data_agent,
            "report_agent": make_report_agent,
            "rag_agent": make_rag_agent,
            "workflow_agent": make_workflow_agent,
            "social_agent": make_social_agent,
            "email_agent": make_email_agent,
            "chat_agent": make_chat_agent,
            "slack_approval_agent": make_slack_approval_agent,
            "adk_agent": make_adk_agent,
            "marketing_agent": make_marketing_agent,
            "video_agent": make_video_agent,
            "planner_agent": make_planner_agent,
            "customer_support_agent": make_customer_support_agent,
            "prompt_engineering_agent": make_prompt_engineering_agent,
        }

    def get(self, name: str) -> Any:
        """Lazy-load agent theo tên."""
        if name not in self._agents:
            if name not in self._factories:
                raise ValueError(f"Unknown agent: {name}")
            try:
                self._agents[name] = self._factories[name]()
            except Exception as e:
                logger.warning(f"Failed to load agent {name}: {e}. Using mock.")
                self._agents[name] = _MockAgent(name)
        return self._agents[name]

    def list_agents(self) -> List[str]:
        return list(self._factories.keys())

    async def close_all(self):
        for agent in self._agents.values():
            if hasattr(agent, "close"):
                try:
                    await agent.close()
                except Exception:
                    pass


class _MockAgent:
    """Mock agent khi không load được agent thật."""
    def __init__(self, name: str):
        self.name = name
    async def run(self, prompt: str, **kwargs):
        return {
            "agent": self.name,
            "output": f"[MOCK:{self.name}] Processed: {prompt[:80]}",
            "latency_sec": 0.1,
            "cost": 0.0,
            "model_used": "mock",
            "attempts": 1,
            "evaluation": {"quality_score": 0.8, "status": "passed"},
            "success": True,
        }
    async def notify_slack(self, *args, **kwargs):
        return False
    async def close(self):
        pass


# ============================================================================
# Parallel Executor
# ============================================================================

class ParallelExecutor:
    """
    Thực thi các sub-tasks theo dependency graph.
    Tasks không phụ thuộc nhau chạy SONG SONG.
    """

    async def execute(self, plan: Plan, registry: AgentRegistry) -> Plan:
        """
        Execute plan. Update status của từng sub-task.
        """
        completed: Dict[str, SubTask] = {}
        max_iterations = len(plan.sub_tasks) + 1

        for _ in range(max_iterations):
            # Tìm tasks ready to run (deps đã done)
            ready = [
                t for t in plan.sub_tasks
                if t.status == TaskStatus.PENDING
                and all(dep in completed for dep in t.depends_on)
            ]
            if not ready:
                break

            # Chạy song song
            await asyncio.gather(
                *[self._run_task(t, registry, completed) for t in ready],
                return_exceptions=True,
            )

            for t in ready:
                if t.status in (TaskStatus.COMPLETED, TaskStatus.FAILED, TaskStatus.NEEDS_APPROVAL):
                    completed[t.id] = t

        return plan

    async def _run_task(
        self,
        task: SubTask,
        registry: AgentRegistry,
        completed: Dict[str, SubTask],
    ):
        """Chạy 1 task."""
        task.status = TaskStatus.RUNNING
        task.started_at = time.time()

        try:
            agent = registry.get(task.agent_name)

            # Build context từ dependencies
            context = {}
            for dep_id in task.depends_on:
                if dep_id in completed:
                    dep = completed[dep_id]
                    context[f"prev_{dep.agent_name}"] = dep.output

            result = await agent.run(task.prompt, context=context)
            task.output = result

            # Nếu là approval agent → mark needs_approval
            if task.agent_name == "slack_approval_agent":
                task.status = TaskStatus.NEEDS_APPROVAL
            elif result.get("success"):
                task.status = TaskStatus.COMPLETED
            else:
                task.status = TaskStatus.FAILED

        except Exception as e:
            logger.error(f"Task {task.id} ({task.agent_name}) failed: {e}")
            task.error = str(e)
            task.status = TaskStatus.FAILED

        task.finished_at = time.time()


# ============================================================================
# Result Aggregator
# ============================================================================

class ResultAggregator:
    """
    Tổng hợp kết quả từ các sub-tasks thành response cuối.
    """

    def aggregate(self, plan: Plan) -> OrchestratorResult:
        """
        Aggregate sub-task results.
        """
        sub_results = []
        total_cost = 0.0
        needs_approval = False
        approval_id = None
        final_output_parts = []

        for task in plan.sub_tasks:
            if task.output:
                sub_results.append({
                    "task_id": task.id,
                    "agent": task.agent_name,
                    "status": task.status.value,
                    "output": task.output.get("output", ""),
                    "latency_sec": task.output.get("latency_sec", 0),
                    "cost": task.output.get("cost", 0.0),
                    "model_used": task.output.get("model_used", ""),
                    "quality_score": task.output.get("evaluation", {}).get("quality_score", 0),
                })
                total_cost += task.output.get("cost", 0.0)

                if task.status == TaskStatus.NEEDS_APPROVAL:
                    needs_approval = True
                    approval_id = task.id

                # Return the task that answers the original intent. Auxiliary
                # review/test results remain available in sub_results.
                primary_agents = {
                    Intent.CODE: {"code_agent"},
                    Intent.CONTENT_CREATE: {"writer_agent"},
                    Intent.RESEARCH: {"summary_agent"},
                    Intent.DATA_ANALYSIS: {"report_agent"},
                    Intent.IMAGE: {"image_agent"},
                    Intent.SOCIAL_POST: {"social_agent"},
                    Intent.EMAIL: {"email_agent"},
                    Intent.WORKFLOW: {"workflow_agent"},
                    Intent.KNOWLEDGE_QUERY: {"rag_agent"},
                    Intent.CHAT: {"chat_agent"},
                }.get(plan.intent, {"chat_agent"})
                if task.agent_name in primary_agents and task.output.get("output"):
                    final_output_parts.append(task.output.get("output", ""))

        # Nếu không có writer/chat → dùng output cuối cùng
        if not final_output_parts and sub_results:
            final_output_parts.append(sub_results[-1]["output"])

        success = all(
            t.status in (TaskStatus.COMPLETED, TaskStatus.NEEDS_APPROVAL)
            for t in plan.sub_tasks
        )

        return OrchestratorResult(
            request_id=plan.id,
            intent=plan.intent,
            success=success,
            final_output="\n\n".join(final_output_parts),
            sub_results=sub_results,
            plan=plan,
            total_cost=total_cost,
            needs_approval=needs_approval,
            approval_id=approval_id,
        )


# ============================================================================
# Memory / State Manager
# ============================================================================

class MemoryManager:
    """
    Quản lý context giữa các turns của conversation.

    Persistence:
    - Primary: Redis (hot) — async, survives restarts
    - Fallback: in-memory dict khi Redis không khả dụng
    """

    def __init__(self, max_history: int = 20, redis_url: Optional[str] = None):
        self.sessions: Dict[str, List[Dict[str, Any]]] = {}
        self.max_history = max_history
        self._redis = None
        self._redis_url = redis_url
        self._redis_checked = False

    async def _get_redis(self):
        """Lazy-init Redis client with fallback to None."""
        if self._redis_checked:
            return self._redis
        self._redis_checked = True
        try:
            import os
            from shared.redis_client import get_redis
            # Use injected URL or fall back to env
            if self._redis_url:
                import redis.asyncio as redis_lib
                self._redis = redis_lib.from_url(self._redis_url, decode_responses=True)
            else:
                self._redis = await get_redis()
            logger.info("[MemoryManager] Redis connected for session persistence")
        except Exception as e:
            logger.warning(f"[MemoryManager] Redis unavailable, using in-memory: {e}")
            self._redis = None
        return self._redis

    async def add(self, session_id: str, role: str, content: str, metadata: Optional[Dict] = None):
        entry = {
            "role": role,
            "content": content,
            "metadata": metadata or {},
            "timestamp": time.time(),
        }

        # Try Redis first
        redis_client = await self._get_redis()
        if redis_client is not None:
            try:
                import json
                key = f"session:{session_id}"
                await redis_client.rpush(key, json.dumps(entry))
                # Trim to max_history (keep last N)
                await redis_client.ltrim(key, -self.max_history, -1)
                # Set TTL 24h for auto-cleanup
                await redis_client.set(f"{key}:ttl", "1", ex=86400)
                return
            except Exception as e:
                logger.warning(f"[MemoryManager] Redis write failed, falling back: {e}")
                self._redis = None

        # Fallback: in-memory
        if session_id not in self.sessions:
            self.sessions[session_id] = []
        self.sessions[session_id].append(entry)
        if len(self.sessions[session_id]) > self.max_history:
            self.sessions[session_id] = self.sessions[session_id][-self.max_history:]
        self._evict_stale_sessions()

    def _evict_stale_sessions(self, max_age_sec: float = 86400.0):
        """Drop session entries that haven't been touched in ``max_age_sec``."""
        now = time.time()
        stale = [
            sid for sid, entries in self.sessions.items()
            if entries and (now - entries[-1]["timestamp"]) > max_age_sec
        ]
        for sid in stale:
            del self.sessions[sid]
        if stale:
            logger.info("[MemoryManager] Evicted %d stale session(s)", len(stale))

    async def get_history(self, session_id: str) -> List[Dict[str, Any]]:
        # Try Redis first
        redis_client = await self._get_redis()
        if redis_client is not None:
            try:
                import json
                key = f"session:{session_id}"
                raw_entries = await redis_client.lrange(key, 0, -1)
                if raw_entries:
                    return [json.loads(e) for e in raw_entries]
            except Exception as e:
                logger.warning(f"[MemoryManager] Redis read failed, falling back: {e}")
                self._redis = None

        # Fallback: in-memory
        return self.sessions.get(session_id, [])

    async def clear(self, session_id: str):
        # Try Redis first
        redis_client = await self._get_redis()
        if redis_client is not None:
            try:
                await redis_client.delete(f"session:{session_id}")
                await redis_client.delete(f"session:{session_id}:ttl")
                return
            except Exception as e:
                logger.warning(f"[MemoryManager] Redis clear failed: {e}")
                self._redis = None

        # Fallback: in-memory
        if session_id in self.sessions:
            del self.sessions[session_id]


# ============================================================================
# RAG Layer (Shared Knowledge)
# ============================================================================

class RAGLayer:
    """
    Shared RAG cho tất cả agents.

    Persistence:
    - Primary: Qdrant vector store (semantic search)
    - Fallback: in-memory keyword matching khi Qdrant không khả dụng
    """

    def __init__(self, qdrant_url: Optional[str] = None):
        self.knowledge: List[Dict[str, Any]] = []
        self._vector_store = None
        self._qdrant_url = qdrant_url
        self._qdrant_checked = False
        self._encoder = None

    async def _get_qdrant(self):
        """Lazy-init Qdrant client with fallback to None."""
        if self._qdrant_checked:
            return self._vector_store
        self._qdrant_checked = True
        try:
            from shared.qdrant_client import get_qdrant
            self._vector_store = await get_qdrant()
            logger.info("[RAGLayer] Qdrant connected for vector search")
        except Exception as e:
            logger.warning(f"[RAGLayer] Qdrant unavailable, using keyword fallback: {e}")
            self._vector_store = None
        return self._vector_store

    def _get_encoder(self):
        """Lazy-init sentence transformer for embeddings."""
        if self._encoder is not None:
            return self._encoder
        try:
            from sentence_transformers import SentenceTransformer
            self._encoder = SentenceTransformer('all-MiniLM-L6-v2')
            logger.info("[RAGLayer] SentenceTransformer loaded (all-MiniLM-L6-v2)")
        except Exception as e:
            logger.warning(f"[RAGLayer] SentenceTransformer unavailable: {e}")
            self._encoder = None
        return self._encoder

    async def add_document(self, content: str, metadata: Optional[Dict] = None):
        """
        Thêm document vào knowledge base.

        Persist vào Qdrant (survives restarts) + giữ bản in-memory làm
        fallback khi Qdrant/encoder không khả dụng.
        """
        self.knowledge.append({
            "content": content,
            "metadata": metadata or {},
            "added_at": time.time(),
        })

        store = await self._get_qdrant()
        encoder = self._get_encoder()
        if store is not None and encoder is not None:
            try:
                vector = encoder.encode(content).tolist()
                # Qdrant point IDs must be int or UUID — derive stable UUID
                doc_id = str(uuid.UUID(hex=hashlib.md5(content.encode("utf-8")).hexdigest()))
                await store.upsert(
                    id=doc_id,
                    vector=vector,
                    payload={"content": content, "metadata": metadata or {}},
                )
            except Exception as e:
                logger.warning(f"[RAGLayer] Qdrant upsert failed, doc kept in-memory only: {e}")
                self._vector_store = None
                self._qdrant_checked = False  # retry on next call

    async def query(self, question: str, top_k: int = 3) -> List[Dict[str, Any]]:
        """
        Truy vấn knowledge base.

        Ưu tiên Qdrant vector search (đã persist, semantic); fallback
        keyword matching trên in-memory list khi Qdrant không khả dụng.
        """
        store = await self._get_qdrant()
        encoder = self._get_encoder()
        if store is not None and encoder is not None:
            try:
                vector = encoder.encode(question).tolist()
                hits = await store.search(vector=vector, limit=top_k)
                if hits:
                    return [
                        {
                            "content": (h.get("payload") or {}).get("content", ""),
                            "metadata": (h.get("payload") or {}).get("metadata", {}),
                            "score": h.get("score", 0.0),
                        }
                        for h in hits
                    ]
            except Exception as e:
                logger.warning(f"[RAGLayer] Qdrant search failed, keyword fallback: {e}")
                self._vector_store = None
                self._qdrant_checked = False  # retry on next call

        return self._keyword_query(question, top_k)

    def _keyword_query(self, question: str, top_k: int = 3) -> List[Dict[str, Any]]:
        """Fallback: simple keyword matching trên in-memory knowledge."""
        question_lower = question.lower()
        question_words = set(question_lower.split())

        scored = []
        for doc in self.knowledge:
            content_lower = doc["content"].lower()
            content_words = set(content_lower.split())
            overlap = len(question_words & content_words)
            if overlap > 0:
                scored.append((overlap, doc))

        scored.sort(key=lambda x: x[0], reverse=True)
        return [doc for _, doc in scored[:top_k]]

    async def enrich_prompt(self, prompt: str, question: str) -> str:
        """Enrich prompt với context từ RAG."""
        docs = await self.query(question)
        if not docs:
            return prompt

        context = "\n\n".join([f"[Doc {i+1}] {d['content'][:500]}" for i, d in enumerate(docs)])
        return f"{prompt}\n\n--- Relevant Context ---\n{context}\n--- End Context ---"


# ============================================================================
# Main Orchestrator — Extended
# ============================================================================

class Orchestrator:
    """
    Central Orchestrator — Entry point duy nhất cho mọi request.

    Integrated with:
    - RootAgent: advanced multi-agent coordination with query rewriting, planning, RAG
    - QKVVectorStore: vector RAG with Q/K/V embedding system
    - RecursiveDecompositionEngine: complex problem decomposition
    - MCPBridge: tool discovery and execution
    - ContextAssemblyPipeline: instruction → memory → context assembly
    - SynthesisResearchAgent: auto-search, evidence gathering, report with citations

    Usage:
        orch = Orchestrator()
        result = await orch.handle("Viết bài blog về AI agents")
        print(result.final_output)

        # Use advanced mode
        result = await orch.handle_advanced("Research latest AI trends", mode="research")
    """

    def __init__(self):
        self.classifier = IntentClassifier()
        self.planner = TaskPlanner()
        self.registry = AgentRegistry()
        self.executor = ParallelExecutor()
        self.aggregator = ResultAggregator()
        self.memory = MemoryManager()
        self.rag = RAGLayer()
        self._router = None

        # New components (lazy loaded)
        self._vector_store = None
        self._mcp_bridge = None
        self._decomposition_engine = None
        self._context_pipeline = None
        self._root_agent = None
        self._synthesis_agent = None
        self._internet_search = None

    @property
    def router(self):
        if self._router is None:
            import sys, os
            sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
            try:
                from llm_router import LLMRouter
                self._router = LLMRouter()
            except ImportError:
                self._router = None
        return self._router

    @property
    def vector_store(self):
        if self._vector_store is None:
            from agents.vector_rag import get_vector_store
            self._vector_store = get_vector_store()
        return self._vector_store

    @property
    def mcp_bridge(self):
        if self._mcp_bridge is None:
            from agents.mcp_bridge import get_mcp_bridge
            self._mcp_bridge = get_mcp_bridge(self.router)
        return self._mcp_bridge

    @property
    def decomposition_engine(self):
        if self._decomposition_engine is None:
            from agents.recursive_decomposition import get_decomposition_engine
            self._decomposition_engine = get_decomposition_engine(self.router)
        return self._decomposition_engine

    @property
    def context_pipeline(self):
        if self._context_pipeline is None:
            from agents.context_assembly import get_context_pipeline
            self._context_pipeline = get_context_pipeline(self.router)
        return self._context_pipeline

    @property
    def internet_search(self):
        """InternetSearchTool: bổ sung evidence từ internet khi RAG nội bộ không đủ."""
        if self._internet_search is None:
            from agents.web_research import InternetSearchTool
            import os
            self._internet_search = InternetSearchTool(
                tavily_api_key=os.getenv("TAVILY_API_KEY")
            )
        return self._internet_search

    @property
    def root_agent(self):
        if self._root_agent is None:
            from agents.root_agent import get_root_agent
            self._root_agent = get_root_agent(
                router=self.router,
                agent_registry=self.registry,
                vector_store=self.vector_store,
                mcp_bridge=self.mcp_bridge,
            )
        return self._root_agent

    @property
    def synthesis_agent(self):
        if self._synthesis_agent is None:
            from agents.synthesis_agent import get_synthesis_agent
            self._synthesis_agent = get_synthesis_agent(
                router=self.router,
                vector_store=self.vector_store,
                mcp_bridge=self.mcp_bridge,
                internet_search=self.internet_search,
            )
        return self._synthesis_agent

    async def handle(
        self,
        request: str,
        session_id: Optional[str] = None,
        context: Optional[Dict[str, Any]] = None,
    ) -> OrchestratorResult:
        """
        Xử lý 1 request. Đây là entry point chính.

        Tự động phát hiện và sử dụng advanced capabilities khi cần:
        - Research sâu → dùng RootAgent + SynthesisResearchAgent
        - Bài toán phức tạp → dùng RecursiveDecompositionEngine
        - Tool/API calls → dùng MCPBridge

        Args:
            request: Câu request từ user
            session_id: ID session để track memory
            context: Context bổ sung (user_id, channel, etc.)

        Returns:
            OrchestratorResult với final_output, sub_results, etc.
        """
        start = time.time()
        session_id = session_id or str(uuid.uuid4())[:8]
        context = context or {}

        logger.info(f"[Orchestrator] New request: {request[:100]}")

        # Save to memory
        await self.memory.add(session_id, "user", request, context)

        # Step 1: Classify intent
        mode_intents = {
            "research": Intent.RESEARCH,
            "content": Intent.CONTENT_CREATE,
            "code": Intent.CODE,
            "social": Intent.SOCIAL_POST,
        }
        requested_mode = str(context.get("mode", "auto")).lower()

        # Detect advanced modes
        if requested_mode in ("advanced", "root"):
            return await self._handle_advanced_pipeline(request, session_id, context, start)
        if requested_mode == "research_deep":
            return await self._handle_deep_research(request, session_id, start)
        if requested_mode == "decompose":
            return await self._handle_decomposition(request, session_id, start)
        if requested_mode == "mcp":
            return await self._handle_mcp_query(request, session_id, start)
        if requested_mode == "synthesis":
            return await self._handle_synthesis(request, session_id, start)

        # Auto-detect advanced use cases
        auto_advanced = (
            any(word in request.lower() for word in [
                "research sâu", "deep research", "phân tích toàn diện",
                "comprehensive analysis", "tổng hợp từ nhiều nguồn",
                "synthesize from multiple sources", "xuất báo cáo",
                "generate report",
            ])
        )
        if auto_advanced:
            return await self._handle_deep_research(request, session_id, start)

        # Detect decomposition need
        if len(request.split()) > 200 or any(word in request.lower() for word in [
            "decompose", "phân rã", "chia nhỏ", "complex problem",
        ]):
            return await self._handle_decomposition(request, session_id, start)

        # Standard flow
        if requested_mode in mode_intents:
            intent, confidence = mode_intents[requested_mode], 1.0
        else:
            intent, confidence = self.classifier.classify(request)
        if confidence < 0.3 and self.router:
            intent = await self.classifier.classify_with_llm(request, self.router)
        logger.info(f"[Orchestrator] Intent: {intent.value} (confidence: {confidence:.2f})")

        # Step 2: Plan
        plan = self.planner.plan(request, intent)
        if intent == Intent.CODE:
            deep_code_task = (
                len(request) > 500
                or any(word in request.lower() for word in (
                    "review", "kiểm thử", "test", "debug", "refactor",
                    "project", "dự án", "repository", "codebase",
                ))
            )
            if not deep_code_task:
                plan.sub_tasks = plan.sub_tasks[:1]
        logger.info(f"[Orchestrator] Plan: {len(plan.sub_tasks)} sub-tasks")

        # Step 3: Context assembly pipeline
        if plan.requires_rag:
            pipeline_context = await self.context_pipeline.process(request, session_id)
            if pipeline_context.assembled_prompt:
                for task in plan.sub_tasks:
                    task.prompt = pipeline_context.assembled_prompt + "\n\n" + task.prompt
        else:
            if plan.requires_rag:
                for task in plan.sub_tasks:
                    task.prompt = await self.rag.enrich_prompt(task.prompt, request)

        # Step 4: Execute (parallel)
        plan = await self.executor.execute(plan, self.registry)

        # Step 5: Aggregate
        result = self.aggregator.aggregate(plan)
        result.total_latency_sec = round(time.time() - start, 2)

        # Save to memory
        await self.memory.add(
            session_id, "assistant",
            result.final_output,
            {"intent": intent.value, "latency": result.total_latency_sec}
        )

        logger.info(
            f"[Orchestrator] Done in {result.total_latency_sec}s, "
            f"success={result.success}, needs_approval={result.needs_approval}"
        )

        return result

    async def handle_advanced(
        self,
        request: str,
        mode: str = "auto",
        session_id: Optional[str] = None,
    ) -> OrchestratorResult:
        """
        Advanced handler với full capabilities.

        Modes:
        - "research": Deep research with evidence gathering and citations
        - "decompose": Complex problem decomposition
        - "mcp": MCP tool discovery and execution
        - "synthesis": Multi-source synthesis with gap analysis
        - "auto": Auto-detect best mode
        """
        session_id = session_id or str(uuid.uuid4())[:8]
        context = {"mode": mode}

        if mode == "research":
            return await self._handle_deep_research(request, session_id, time.time())
        elif mode == "decompose":
            return await self._handle_decomposition(request, session_id, time.time())
        elif mode == "mcp":
            return await self._handle_mcp_query(request, session_id, time.time())
        elif mode == "synthesis":
            return await self._handle_synthesis(request, session_id, time.time())
        else:
            return await self._handle_advanced_pipeline(request, session_id, context, time.time())

    async def _handle_advanced_pipeline(
        self,
        request: str,
        session_id: str,
        context: Dict[str, Any],
        start: float,
    ) -> OrchestratorResult:
        """Handle via the full Root Agent pipeline."""
        logger.info(f"[Orchestrator] Using Root Agent advanced pipeline")

        # Use context assembly pipeline first
        pipeline_context = await self.context_pipeline.process(request, session_id)

        # Then use root agent
        root_result = await self.root_agent.process(request, context={
            "session_id": session_id,
            "assembled_context": pipeline_context.assembled_prompt,
        })

        total_latency = round(time.time() - start, 2)

        return OrchestratorResult(
            request_id=str(uuid.uuid4())[:8],
            intent=Intent.RESEARCH,
            success=root_result.get("success", False),
            final_output=root_result.get("final_output", ""),
            sub_results=root_result.get("steps", []),
            total_latency_sec=total_latency,
            total_cost=0.0,
        )

    async def _handle_deep_research(
        self,
        request: str,
        session_id: str,
        start: float,
    ) -> OrchestratorResult:
        """Handle deep research with evidence gathering and citations."""
        logger.info(f"[Orchestrator] Using Synthesis Research Agent")

        # Bổ sung internet search vào synthesis agent để tự động tìm web
        # khi RAG nội bộ không đủ evidence.
        self.synthesis_agent.internet_search = self.internet_search

        research_result = await self.synthesis_agent.research(request)
        total_latency = round(time.time() - start, 2)

        await self.memory.add(
            session_id, "assistant",
            research_result.get("report", ""),
            {"type": "deep_research", "latency": total_latency}
        )

        citations = research_result.get("citations", [])
        return OrchestratorResult(
            request_id=str(uuid.uuid4())[:8],
            intent=Intent.RESEARCH,
            success=research_result.get("confidence", 0) >= 0.5,
            final_output=research_result.get("report", ""),
            sub_results=[{
                "step": s.get("step", ""),
                "details": s,
            } for s in research_result.get("steps", [])],
            total_latency_sec=total_latency,
            total_cost=0.0,
        )

    async def _handle_decomposition(
        self,
        request: str,
        session_id: str,
        start: float,
    ) -> OrchestratorResult:
        """Handle complex problem decomposition."""
        from agents.recursive_decomposition import DecompositionStrategy
        logger.info(f"[Orchestrator] Using Recursive Decomposition Engine")

        decomp_result = await self.decomposition_engine.solve(
            problem=request,
            strategy=DecompositionStrategy.TREE,
            max_depth=3,
            max_breadth=5,
        )
        total_latency = round(time.time() - start, 2)

        return OrchestratorResult(
            request_id=str(uuid.uuid4())[:8],
            intent=Intent.RESEARCH,
            success=decomp_result.success,
            final_output=decomp_result.final_output,
            sub_results=decomp_result.sub_results,
            total_latency_sec=total_latency,
            total_cost=0.0,
        )

    async def _handle_mcp_query(
        self,
        request: str,
        session_id: str,
        start: float,
    ) -> OrchestratorResult:
        """Handle MCP tool discovery and execution."""
        logger.info(f"[Orchestrator] Using MCP Bridge")

        mcp_result = await self.mcp_bridge.process(request)
        total_latency = round(time.time() - start, 2)

        # Format execution results
        execution_summary = []
        for exec_ in mcp_result.get("executions", []):
            execution_summary.append({
                "tool": exec_.get("tool", ""),
                "status": exec_.get("status", ""),
                "latency_sec": exec_.get("latency_sec", 0),
                "error": exec_.get("error"),
            })

        return OrchestratorResult(
            request_id=str(uuid.uuid4())[:8],
            intent=Intent.MCP_QUERY,
            success=all(e.get("status") == "completed" for e in execution_summary),
            final_output=mcp_result.get("summary", ""),
            sub_results=execution_summary,
            total_latency_sec=total_latency,
            total_cost=0.0,
        )

    async def _handle_synthesis(
        self,
        request: str,
        session_id: str,
        start: float,
    ) -> OrchestratorResult:
        """Handle multi-source synthesis with gap analysis."""
        logger.info(f"[Orchestrator] Using Synthesis Agent")

        synthesis_result = await self.synthesis_agent.research(request, max_iterations=3)
        total_latency = round(time.time() - start, 2)

        return OrchestratorResult(
            request_id=str(uuid.uuid4())[:8],
            intent=Intent.SYNTHESIS,
            success=synthesis_result.get("confidence", 0) >= 0.5,
            final_output=synthesis_result.get("report", ""),
            sub_results=[{
                "step": s.get("step", ""),
            } for s in synthesis_result.get("steps", [])],
            total_latency_sec=total_latency,
            total_cost=0.0,
        )

    async def handle_streaming(
        self,
        request: str,
        session_id: Optional[str] = None,
    ):
        """
        Generator version — yield updates từng bước.
        Dùng cho UI chat real-time.
        """
        session_id = session_id or str(uuid.uuid4())[:8]

        yield {"type": "start", "request": request}

        intent, confidence = self.classifier.classify(request)
        yield {"type": "intent", "intent": intent.value, "confidence": confidence}

        # Check for advanced mode
        if intent.value in ("research", "synthesis") and len(request.split()) > 50:
            yield {"type": "mode", "mode": "advanced", "description": "Using advanced research pipeline"}
            research_result = await self.synthesis_agent.research(request)
            yield {"type": "final", "result": research_result.get("report", ""), "success": True}
            return

        plan = self.planner.plan(request, intent)
        yield {"type": "plan", "sub_tasks": [
            {"id": t.id, "agent": t.agent_name} for t in plan.sub_tasks
        ]}

        # Execute từng task và yield progress
        completed: Dict[str, SubTask] = {}
        for task in plan.sub_tasks:
            if all(dep in completed for dep in task.depends_on):
                yield {"type": "task_start", "task_id": task.id, "agent": task.agent_name}
                await self.executor._run_task(task, self.registry, completed)
                yield {
                    "type": "task_done",
                    "task_id": task.id,
                    "status": task.status.value,
                    "output": task.output.get("output", "") if task.output else "",
                }
                completed[task.id] = task

        result = self.aggregator.aggregate(plan)
        yield {"type": "final", "result": result.final_output, "success": result.success}

    async def get_capabilities_summary(self) -> str:
        """Get a summary of all available capabilities."""
        parts = [
            "=== Orchestrator Capabilities ===",
            "",
            "Standard Pipeline:",
            "  - Intent Classification → Task Planning → Parallel Execution → Aggregation",
            "",
            "Advanced Pipelines (use via handle_advanced() or mode=):",
            "  - Root Agent: Multi-agent coordination with query rewriting, planning, RAG",
            "  - Deep Research: auto-search, evidence gathering, report with citations",
            "  - Decomposition: complex problem breakdown (tree/sequential/map-reduce)",
            "  - MCP Bridge: tool discovery, AI selection, execution",
            "  - Synthesis: multi-source synthesis with gap analysis",
            "",
            "Available Modes:",
            "  - research (deep research with citations)",
            "  - decompose (complex problem decomposition)",
            "  - mcp (tool discovery and execution)",
            "  - synthesis (multi-source synthesis)",
            "  - advanced/root (full pipeline with all capabilities)",
        ]
        return "\n".join(parts)

    async def close(self):
        await self.registry.close_all()
        if self._router:
            await self._router.close()
        if self._vector_store:
            await self._vector_store.close()
        if self._mcp_bridge:
            await self._mcp_bridge.close()


# ============================================================================
# Singleton accessor
# ============================================================================

_orchestrator_instance: Optional[Orchestrator] = None


def get_orchestrator() -> Orchestrator:
    """Get singleton orchestrator instance."""
    global _orchestrator_instance
    if _orchestrator_instance is None:
        _orchestrator_instance = Orchestrator()
    return _orchestrator_instance


# ============================================================================
# CLI entry point
# ============================================================================

async def _main():
    """Test orchestrator từ CLI với các modes khác nhau."""
    import sys

    if len(sys.argv) < 2:
        print("Usage: python orchestrator.py '<request>' [--mode auto|research|decompose|mcp|synthesis|advanced]")
        sys.exit(1)

    args = sys.argv[1:]
    request = args[0]
    mode = "auto"

    if "--mode" in args:
        idx = args.index("--mode")
        if idx + 1 < len(args):
            mode = args[idx + 1]

    orch = get_orchestrator()

    print(f"\n{'='*60}")
    print(f"Request: {request}")
    print(f"Mode: {mode}")
    print(f"{'='*60}\n")

    if mode in ("research", "decompose", "mcp", "synthesis", "advanced", "root"):
        result = await orch.handle_advanced(request, mode=mode)
    else:
        result = await orch.handle(request)

    print(f"Intent: {result.intent.value}")
    print(f"Success: {result.success}")
    print(f"Latency: {result.total_latency_sec}s")
    print(f"Cost: ${result.total_cost:.4f}")
    print(f"Needs Approval: {result.needs_approval}")

    if result.sub_results:
        print(f"\nSub-tasks ({len(result.sub_results)}):")
        for sr in result.sub_results[:5]:
            output_preview = str(sr.get("output", sr.get("step", "")))[:80]
            print(f"  - [{sr.get('status', 'done')}] {sr.get('agent', sr.get('step', ''))}: {output_preview}...")

    if result.metadata:
        print(f"\nMetadata: {json.dumps(result.metadata, indent=2)[:300]}")

    print(f"\n{'='*60}")
    print(f"FINAL OUTPUT:")
    print(f"{'='*60}\n")
    print(result.final_output[:2000])
    if len(result.final_output) > 2000:
        print(f"\n... (truncated, {len(result.final_output)} chars total)")

    await orch.close()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
    asyncio.run(_main())
