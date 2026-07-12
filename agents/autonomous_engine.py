"""Autonomous Engine — self-running goal generation, task creation, and dispatch."""

from __future__ import annotations

import asyncio
import json
import logging
import random
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from agents.task_scheduler import ScheduledTask, TaskPriority, TaskScheduler

logger = logging.getLogger(__name__)


@dataclass
class Goal:
    """Autonomous goal the system tries to achieve."""

    id: str
    name: str
    description: str
    priority: TaskPriority = TaskPriority.MEDIUM
    interval_sec: float = 3600.0
    max_concurrency: int = 2
    success_rate: float = 1.0
    enabled: bool = True
    metadata: Dict[str, Any] = field(default_factory=dict)


class AutonomousEngine:
    """
    Self-running agent system.

    It generates goals, converts goals into scheduled tasks, and dispatches them
    through the existing TaskScheduler.
    """

    def __init__(self, scheduler: Optional[TaskScheduler] = None):
        self.scheduler = scheduler or TaskScheduler()
        self._goals: Dict[str, Goal] = {}
        self._running_repeaters: Dict[str, str] = {}

    def register_goal(self, goal: Goal) -> str:
        """Register a new autonomous goal."""
        self._goals[goal.id] = goal
        logger.info("Registered goal %s: %s", goal.id, goal.name)
        return goal.id

    async def start_goal(self, goal_id: str) -> Optional[str]:
        goal = self._goals.get(goal_id)
        if not goal or not goal.enabled:
            return None

        async def generate_and_run() -> Dict[str, Any]:
            tasks = await self._realize_goal(goal)
            results = []
            for task in tasks:
                completed = await self.scheduler.run_once(task)
                results.append({
                    "task_id": completed.id,
                    "status": completed.status.value,
                    "output": getattr(completed.result, "final_output", completed.result),
                    "latency_sec": getattr(completed.result, "total_latency_sec", None),
                })
            return {"goal_id": goal.id, "tasks": results}

        repeater_id = await self.scheduler.submit_repeating(
            task_id=f"goal:{goal.id}",
            name=goal.name,
            coroutine_factory=generate_and_run,
            interval_sec=goal.interval_sec,
            priority=goal.priority,
        )
        self._running_repeaters[goal_id] = repeater_id
        logger.info("Started goal %s repeater=%s", goal_id, repeater_id)
        return repeater_id

    async def stop_goal(self, goal_id: str) -> bool:
        repeater_id = self._running_repeaters.pop(goal_id, None)
        if not repeater_id:
            return False
        await self.scheduler.drain()
        logger.info("Stopped goal %s", goal_id)
        return True

    async def _realize_goal(self, goal: Goal) -> List[ScheduledTask]:
        """Turn a goal into concrete tasks."""
        now = time.time()

        async def run_content_cycle() -> Dict[str, Any]:
            from agents.orchestrator import get_orchestrator, Intent
            from agents.all_agents import WriterAgent, SEOAgent
            topics = [
                "AI Agents tự hành",
                "Tự động hóa cá nhân",
                "RAG và Memory",
                "Self-healing systems",
                "LLM routing",
            ]
            topic = random.choice(topics)
            request = f"Viết blog 800 từ về: {topic}"
            orch = get_orchestrator()
            result = await orch.handle(request)
            return {
                "goal": goal.id,
                "topic": topic,
                "success": result.success,
                "output": result.final_output,
            }

        async def run_research_cycle() -> Dict[str, Any]:
            from agents.orchestrator import get_orchestrator
            queries = [
                "OpenRouter models comparison",
                "LangChain vs CrewAI",
                "Best practices for personal AI",
            ]
            query = random.choice(queries)
            orch = get_orchestrator()
            result = await orch.handle(f"Research và tóm tắt: {query}")
            return {"goal": goal.id, "query": query, "success": result.success}

        async def run_health_cycle() -> Dict[str, Any]:
            from agents.orchestrator import get_orchestrator
            orch = get_orchestrator()
            try:
                health = await orch.handle("Kiểm tra health hệ thống")
                return {"goal": goal.id, "success": True, "output": health.final_output}
            except Exception as exc:
                return {"goal": goal.id, "success": False, "error": str(exc)}

        async def run_social_cycle() -> Dict[str, Any]:
            from agents.orchestrator import get_orchestrator
            orch = get_orchestrator()
            result = await orch.handle(
                "Sinh 1 caption social media về AI automation và QR/STK"
            )
            return {"goal": goal.id, "success": result.success, "output": result.final_output}

        async def run_news_cycle() -> Dict[str, Any]:
            from agents.orchestrator import get_orchestrator
            orch = get_orchestrator()
            result = await orch.handle("Crawl và tóm tắt 5 tin AI mới nhất")
            return {"goal": goal.id, "success": result.success, "output": result.final_output}

        async def run_code_review_cycle() -> Dict[str, Any]:
            from agents.orchestrator import get_orchestrator
            orch = get_orchestrator()
            result = await orch.handle("Review code quality platform, đưa ra cải tiến")
            return {"goal": goal.id, "success": result.success, "output": result.final_output}

        async def run_backup_cycle() -> Dict[str, Any]:
            return {
                "goal": goal.id,
                "success": True,
                "output": "Backup/retention policy check",
            }

        factories = {
            "content_auto": run_content_cycle,
            "research_auto": run_research_cycle,
            "health_auto": run_health_cycle,
            "social_auto": run_social_cycle,
            "news_auto": run_news_cycle,
            "code_review_auto": run_code_review_cycle,
            "backup_policy_auto": run_backup_cycle,
        }

        factory = factories.get(goal.metadata.get("kind"))
        if not factory:
            raise ValueError(f"Unknown goal kind: {goal.metadata.get('kind')}")

        return [
            ScheduledTask(
                id=f"{goal.id}:{int(now)}",
                name=goal.name,
                coroutine_factory=factory,
                priority=goal.priority,
                max_retries=2,
                tags=["autonomous", goal.id],
                metadata={"goal": goal.id},
            )
        ]

    def default_goals(self) -> List[Goal]:
        return [
            Goal(
                id="content_auto",
                name="Content Auto Creation",
                description="Tự động viết bài blog/social theo chu kỳ",
                priority=TaskPriority.HIGH,
                interval_sec=3600.0,
                metadata={"kind": "content_auto"},
            ),
            Goal(
                id="research_auto",
                name="Auto Research",
                description="Tự động research chủ đề hot và lưu vào knowledge",
                priority=TaskPriority.MEDIUM,
                interval_sec=7200.0,
                metadata={"kind": "research_auto"},
            ),
            Goal(
                id="social_auto",
                name="Social Auto Post",
                description="Tự động đăng bài kèm QR/STK",
                priority=TaskPriority.MEDIUM,
                interval_sec=21600.0,
                metadata={"kind": "social_auto"},
            ),
            Goal(
                id="health_auto",
                name="Health Check",
                description="Kiểm tra services và tự heal",
                priority=TaskPriority.CRITICAL,
                interval_sec=60.0,
                metadata={"kind": "health_auto"},
            ),
            Goal(
                id="news_auto",
                name="News Auto Summary",
                description="Tóm tắt tin tức AI mới",
                priority=TaskPriority.LOW,
                interval_sec=14400.0,
                metadata={"kind": "news_auto"},
            ),
            Goal(
                id="code_review_auto",
                name="Code Review",
                description="Review code tự động định kỳ",
                priority=TaskPriority.LOW,
                interval_sec=86400.0,
                metadata={"kind": "code_review_auto"},
            ),
            Goal(
                id="backup_policy_auto",
                name="Backup Policy",
                description="Kiểm tra backup/retention",
                priority=TaskPriority.LOW,
                interval_sec=86400.0,
                metadata={"kind": "backup_policy_auto"},
            ),
        ]