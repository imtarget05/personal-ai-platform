"""Monitoring — Prometheus metrics and health snapshot hooks for autonomous agents."""

from __future__ import annotations

import logging
import time
from typing import Any, Dict, List, Optional

try:
    from prometheus_client import Counter, Gauge, Histogram, generate_latest, CONTENT_TYPE_LATEST
    PROMETHEUS_AVAILABLE = True
except ImportError:
    PROMETHEUS_AVAILABLE = False

logger = logging.getLogger(__name__)

if PROMETHEUS_AVAILABLE:
    AUTONOMOUS_GOALS = Gauge("pap_autonomous_goals", "Registered autonomous goals", ["goal_id", "enabled"])
    AUTONOMOUS_TASKS = Counter("pap_autonomous_tasks_total", "Scheduled tasks", ["goal_id", "status"])
    AUTONOMOUS_LATENCY = Histogram("pap_autonomous_latency_seconds", "Autonomous task latency", ["goal_id"])
    AUTONOMOUS_FAILURES = Counter("pap_autonomous_failures_total", "Failed autonomous tasks", ["goal_id"])
    LIFECYCLE_STATE = Gauge("pap_autonomous_lifecycle_state", "Lifecycle state", ["state"])
else:
    AUTONOMOUS_GOALS = AUTONOMOUS_TASKS = AUTONOMOUS_LATENCY = AUTONOMOUS_FAILURES = LIFECYCLE_STATE = None  # type: ignore[assignment]


class AutonomousMonitor:
    """Monitoring helper for the autonomous agent subsystem."""

    def __init__(self) -> None:
        self._snapshots: List[Dict[str, Any]] = []
        self._last_snapshot: Dict[str, Any] = {}
        self._goal_states: Dict[str, Dict[str, Any]] = {}

    def snapshot(self, lifecycle_status: Dict[str, Any]) -> Dict[str, Any]:
        self._last_snapshot = {
            "timestamp": time.time(),
            "status": lifecycle_status,
        }
        self._snapshots.append(self._last_snapshot)
        if len(self._snapshots) > 1000:
            self._snapshots = self._snapshots[-1000:]
        return self._last_snapshot

    def update_goal_state(self, goal_id: str, enabled: bool, last_success: Optional[bool] = None) -> None:
        state = self._goal_states.setdefault(goal_id, {})
        state["enabled"] = enabled
        if last_success is not None:
            state["last_success"] = last_success

        if PROMETHEUS_AVAILABLE and AUTONOMOUS_GOALS:
            AUTONOMOUS_GOALS.labels(goal_id=goal_id, enabled=str(enabled).lower()).set(1 if enabled else 0)

    def record_task(self, goal_id: str, status: str, latency_sec: Optional[float] = None, failed: bool = False) -> None:
        if PROMETHEUS_AVAILABLE:
            if AUTONOMOUS_TASKS:
                AUTONOMOUS_TASKS.labels(goal_id=goal_id, status=status).inc()
            if failed and AUTONOMOUS_FAILURES:
                AUTONOMOUS_FAILURES.labels(goal_id=goal_id).inc()
            if latency_sec is not None and AUTONOMOUS_LATENCY:
                AUTONOMOUS_LATENCY.labels(goal_id=goal_id).observe(latency_sec)

    def record_lifecycle_state(self, state: str) -> None:
        if PROMETHEUS_AVAILABLE and LIFECYCLE_STATE:
            LIFECYCLE_STATE.labels(state=state).set(1)

    def last_snapshot(self) -> Dict[str, Any]:
        return self._last_snapshot

    def history(self) -> List[Dict[str, Any]]:
        return list(self._snapshots)