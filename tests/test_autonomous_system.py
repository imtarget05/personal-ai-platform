"""Tests for the autonomous agent system."""

from __future__ import annotations

import asyncio

import pytest

from agents.autonomous_engine import AutonomousEngine, Goal
from agents.lifecycle import AutonomousLifecycle
from agents.task_scheduler import ScheduledTask, TaskPriority, TaskScheduler


@pytest.fixture()
def scheduler():
    return TaskScheduler()


@pytest.fixture()
def engine(scheduler):
    return AutonomousEngine(scheduler=scheduler)


def test_scheduler_submit_and_tick(scheduler: TaskScheduler):
    async def fake_task():
        return {"ok": True}

    task = ScheduledTask(id="t1", name="fake", coroutine_factory=fake_task, priority=TaskPriority.HIGH)

    async def submit_and_tick():
        await scheduler.submit(task)
        assert task in scheduler.pending
        return await scheduler.tick()

    completed = asyncio.run(submit_and_tick())
    assert len(completed) == 1
    assert completed[0].status.value == "completed"
    assert completed[0].result == {"ok": True}


def test_scheduler_retry_backoff(scheduler: TaskScheduler):
    call_count = {"n": 0}

    async def flaky_task():
        call_count["n"] += 1
        if call_count["n"] < 2:
            raise RuntimeError("fail once")
        return {"ok": True}

    task = ScheduledTask(id="t2", name="flaky", coroutine_factory=flaky_task, max_retries=2, retry_backoff=0.1)
    asyncio.get_event_loop().run_until_complete(scheduler.submit(task))
    asyncio.get_event_loop().run_until_complete(scheduler.tick())
    assert call_count["n"] == 1
    retries = [t for t in scheduler._tasks.values() if t.status.value == "retry"]
    assert len(retries) == 1
    import time
    time.sleep(0.2)
    asyncio.get_event_loop().run_until_complete(scheduler.tick())
    completed = [t for t in scheduler._tasks.values() if t.status.value == "completed"]
    assert len(completed) == 1
    assert completed[0].result == {"ok": True}


def test_autonomous_engine_goal_registration(engine: AutonomousEngine):
    goals = engine.default_goals()
    assert len(goals) == 7
    ids = {g.id for g in goals}
    assert ids == {
        "content_auto",
        "research_auto",
        "social_auto",
        "health_auto",
        "news_auto",
        "code_review_auto",
        "backup_policy_auto",
    }


def test_lifecycle_status_transitions(engine: AutonomousEngine):
    lifecycle = AutonomousLifecycle(engine=engine, tick_interval=0.1)

    status_before = lifecycle.status()
    assert status_before["state"] == "idle"
    assert status_before["pending_tasks"] == 0