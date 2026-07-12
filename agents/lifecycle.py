"""Autonomous Lifecycle — run loop, pause/resume, graceful shutdown for self-running agents."""

from __future__ import annotations

import asyncio
import logging
import signal
import time
from typing import Any, Dict, List, Optional

from agents.autonomous_engine import AutonomousEngine
from agents.task_scheduler import TaskScheduler, TaskStatus

logger = logging.getLogger(__name__)


class AutonomousLifecycle:
    """
    Lifecycle manager for the self-running agent system.

    Features:
    - Run loop with configurable tick interval
    - Pause/resume goals
    - Graceful shutdown on SIGINT/SIGTERM
    - Health monitoring
    """

    def __init__(
        self,
        engine: Optional[AutonomousEngine] = None,
        scheduler: Optional[TaskScheduler] = None,
        tick_interval: float = 5.0,
    ):
        self.engine = engine or AutonomousEngine(scheduler)
        self.scheduler = self.engine.scheduler
        self.tick_interval = tick_interval
        self._state = "idle"
        self._paused_goals: List[str] = []
        self._started_at: Optional[float] = None
        self._tick_count = 0
        self._shutdown_event = asyncio.Event()

    async def start(self, goal_ids: Optional[List[str]] = None) -> None:
        """Start the autonomous system."""
        if self._state != "idle":
            raise RuntimeError(f"Cannot start in state: {self._state}")

        self._state = "running"
        self._started_at = time.time()
        logger.info("Starting autonomous lifecycle...")

        # Register default goals if not already registered
        goals = self.engine.default_goals() if not self.engine._goals else []
        for goal in goals:
            self.engine.register_goal(goal)

        # Start goals
        target_goals = goal_ids or list(self.engine._goals.keys())
        for goal_id in target_goals:
            await self.engine.start_goal(goal_id)

        # Setup signal handlers
        loop = asyncio.get_running_loop()
        for sig in (signal.SIGINT, signal.SIGTERM):
            try:
                loop.add_signal_handler(sig, lambda: asyncio.create_task(self.shutdown()))
            except NotImplementedError:
                pass

        # Main run loop
        await self._run_loop()

    async def _run_loop(self) -> None:
        """Main run loop."""
        logger.info("Entering run loop, tick_interval=%.1fs", self.tick_interval)
        try:
            while self._state == "running" and not self._shutdown_event.is_set():
                self._tick_count += 1
                try:
                    completed = await self.scheduler.tick()
                    if completed:
                        logger.debug("Tick %d: completed %d tasks", self._tick_count, len(completed))
                except Exception as exc:
                    logger.warning("Tick %d failed: %s", self._tick_count, exc)

                # Health snapshot
                if self._tick_count % 12 == 0:
                    await self._log_health()

                await asyncio.sleep(self.tick_interval)
        except asyncio.CancelledError:
            logger.info("Run loop cancelled")

    async def _log_health(self) -> None:
        pending = len(self.scheduler.pending)
        running = len(self.scheduler.running)
        failed = len(self.scheduler.failed)
        uptime = time.time() - (self._started_at or time.time())
        logger.info(
            "Health: uptime=%.1fs pending=%d running=%d failed=%d",
            uptime, pending, running, failed,
        )

    async def shutdown(self) -> None:
        """Graceful shutdown."""
        if self._state in ("shutdown", "idle"):
            return
        self._state = "shutdown"
        logger.info("Shutting down autonomous lifecycle...")
        self._shutdown_event.set()
        await self.scheduler.drain()
        self._state = "idle"
        logger.info("Shutdown complete")

    async def pause_goal(self, goal_id: str) -> bool:
        """Pause a specific goal."""
        return await self.engine.stop_goal(goal_id)

    async def resume_goal(self, goal_id: str) -> Optional[str]:
        """Resume a previously paused goal."""
        return await self.engine.start_goal(goal_id)

    @property
    def state(self) -> str:
        return self._state

    @property
    def uptime_sec(self) -> float:
        if not self._started_at:
            return 0.0
        return time.time() - self._started_at

    def status(self) -> Dict[str, Any]:
        return {
            "state": self._state,
            "uptime_sec": round(self.uptime_sec, 2),
            "tick_count": self._tick_count,
            "pending_tasks": len(self.scheduler.pending),
            "running_tasks": len(self.scheduler.running),
            "failed_tasks": len(self.scheduler.failed),
            "goals": list(self.engine._goals.keys()),
            "paused_goals": list(self._paused_goals),
        }