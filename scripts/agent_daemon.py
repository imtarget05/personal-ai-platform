#!/usr/bin/env python3
"""Agent Daemon — self-running autonomous agent system entrypoint."""

from __future__ import annotations

import asyncio
import logging
import sys
from typing import List, Optional

from agents.autonomous_engine import AutonomousEngine
from agents.lifecycle import AutonomousLifecycle
from agents.monitoring import AutonomousMonitor


def setup_logging(level_name: str = "INFO") -> None:
    logging.basicConfig(
        level=getattr(logging, level_name, logging.INFO),
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        stream=sys.stdout,
    )


async def async_main(goal_ids: Optional[List[str]] = None, tick_interval: float = 5.0) -> int:
    setup_logging()
    monitor = AutonomousMonitor()
    lifecycle = AutonomousLifecycle(tick_interval=tick_interval)
    try:
        await lifecycle.start(goal_ids=goal_ids)
    except KeyboardInterrupt:
        logging.getLogger(__name__).info("Interrupted")
    finally:
        monitor.record_lifecycle_state("idle")
        logging.getLogger(__name__).info(
            "Final status: %s",
            lifecycle.status(),
        )
    return 0


def main(argv: Optional[List[str]] = None) -> int:
    argv = argv or sys.argv[1:]
    goal_ids = [x for x in argv if not x.startswith("-")]
    tick_interval = 5.0
    if "--tick" in argv:
        idx = argv.index("--tick")
        if idx + 1 < len(argv):
            try:
                tick_interval = float(argv[idx + 1])
            except ValueError:
                pass
    return asyncio.run(async_main(goal_ids=goal_ids or None, tick_interval=tick_interval))


if __name__ == "__main__":
    raise SystemExit(main())