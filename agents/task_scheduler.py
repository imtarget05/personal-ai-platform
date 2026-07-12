"""Task Scheduler — priority queue with cron/interval support for autonomous agents."""

from __future__ import annotations

import asyncio
import heapq
import logging
import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Awaitable, Callable, Dict, List, Optional

logger = logging.getLogger(__name__)


class TaskPriority(int, Enum):
    CRITICAL = 0
    HIGH = 1
    MEDIUM = 2
    LOW = 3


class TaskStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    RETRY = "retry"


@dataclass(order=False)
class ScheduledTask:
    id: str
    name: str
    coroutine_factory: Callable[[], Awaitable[Any]]
    priority: TaskPriority = TaskPriority.MEDIUM
    status: TaskStatus = TaskStatus.PENDING
    retries: int = 0
    max_retries: int = 2
    retry_backoff: float = 1.0
    scheduled_at: float = field(default_factory=time.time)
    started_at: Optional[float] = None
    finished_at: Optional[float] = None
    result: Optional[Any] = None
    error: Optional[str] = None
    tags: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)

    def __lt__(self, other: "ScheduledTask") -> bool:
        if not isinstance(other, ScheduledTask):
            return NotImplemented
        return (self.priority.value, self.scheduled_at) < (other.priority.value, other.scheduled_at)


class TaskScheduler:
    """
    Priority-based task scheduler for autonomous agents.

    Supports repeated tasks via configurable intervals or cron-lite schedules.
    """

    def __init__(self):
        self._queue: List[ScheduledTask] = []
        self._tasks: Dict[str, ScheduledTask] = {}
        self._running: Dict[str, asyncio.Task[Any]] = {}
        self._lock = asyncio.Lock()
        self._shutdown = False

    async def submit(self, task: ScheduledTask) -> str:
        async with self._lock:
            self._tasks[task.id] = task
            heapq.heappush(self._queue, task)
            logger.debug("Scheduled task %s priority=%s", task.id, task.priority.name)
        return task.id

    async def submit_repeating(
        self,
        task_id: str,
        name: str,
        coroutine_factory: Callable[[], Awaitable[Any]],
        interval_sec: float = 60.0,
        priority: TaskPriority = TaskPriority.MEDIUM,
        max_retries: int = 2,
        **kwargs: Any,
    ) -> str:
        """Schedule a task that repeats every interval_sec."""

        async def repeat_until_shutdown() -> Any:
            while not self._shutdown:
                start = time.time()
                child = ScheduledTask(
                    id=f"{task_id}:{int(start)}",
                    name=name,
                    coroutine_factory=coroutine_factory,
                    priority=priority,
                    max_retries=max_retries,
                    metadata=dict(kwargs),
                )
                await self.submit(child)
                # wait for completion or shutdown
                while child.status in (TaskStatus.PENDING, TaskStatus.RUNNING) and not self._shutdown:
                    await asyncio.sleep(0.1)
                elapsed = time.time() - start
                if elapsed < interval_sec and not self._shutdown:
                    await asyncio.sleep(max(0.0, interval_sec - elapsed))

        repeating = asyncio.create_task(repeat_until_shutdown(), name=task_id)
        self._running[task_id] = repeating
        return task_id

    async def run_once(self, task: ScheduledTask) -> ScheduledTask:
        task.status = TaskStatus.RUNNING
        task.started_at = time.time()
        try:
            result = await task.coroutine_factory()
            task.result = result
            task.status = TaskStatus.COMPLETED
            task.finished_at = time.time()
            logger.info("Task %s completed in %.2fs", task.id, task.finished_at - task.started_at)
        except Exception as exc:  # pragma: no cover - defensive
            logger.warning("Task %s failed: %s", task.id, exc)
            task.error = str(exc)
            task.finished_at = time.time()
            if task.retries < task.max_retries:
                backoff = task.retry_backoff * (2**task.retries)
                task.retries += 1
                task.status = TaskStatus.RETRY
                task.scheduled_at = time.time() + backoff
                heapq.heappush(self._queue, task)
            else:
                task.status = TaskStatus.FAILED
        return task

    async def tick(self) -> List[ScheduledTask]:
        """
        Run one scheduler tick. Returns tasks that completed this tick.
        """
        async with self._lock:
            if self._shutdown:
                return []

            now = time.time()
            ready: List[ScheduledTask] = []
            completed_now: List[ScheduledTask] = []

            while self._queue and self._queue[0].scheduled_at <= now:
                task = heapq.heappop(self._queue)
                if task.status in (TaskStatus.CANCELLED, TaskStatus.COMPLETED, TaskStatus.FAILED):
                    continue
                ready.append(task)

            runners = []
            for task in ready:
                self._tasks[task.id] = task
                runner = asyncio.create_task(self.run_once(task), name=task.id)
                self._running[task.id] = runner
                runners.append(runner)

        for runner in runners:
            await runner

        for task in ready:
            if task.status in (TaskStatus.COMPLETED, TaskStatus.FAILED):
                completed_now.append(task)

        return completed_now

    async def cancel(self, task_id: str) -> bool:
        async with self._lock:
            task = self._tasks.get(task_id)
            if not task:
                return False
            task.status = TaskStatus.CANCELLED
            runner = self._running.pop(task_id, None)
            if runner:
                runner.cancel()
            return True

    async def drain(self) -> None:
        async with self._lock:
            self._shutdown = True
            for runner in list(self._running.values()):
                if not runner.done():
                    runner.cancel()
            for task in list(self._tasks.values()):
                if task.status in (TaskStatus.PENDING, TaskStatus.RETRY):
                    task.status = TaskStatus.CANCELLED

    @property
    def pending(self) -> List[ScheduledTask]:
        return [t for t in self._tasks.values() if t.status == TaskStatus.PENDING]

    @property
    def running(self) -> List[ScheduledTask]:
        return [t for t in self._tasks.values() if t.status == TaskStatus.RUNNING]

    @property
    def failed(self) -> List[ScheduledTask]:
        return [t for t in self._tasks.values() if t.status == TaskStatus.FAILED]