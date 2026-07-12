#!/usr/bin/env python3
"""Self-Healing Monitoring — Auto-restart services, Slack alerts, health checks.

Usage:
    python scripts/self_heal.py
    python scripts/self_heal.py --daemon
"""

import asyncio
import argparse
import json
import logging
import os
import subprocess
import sys
import time
from datetime import datetime
from typing import Dict, List, Optional

import sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'packages', 'shared-python'))

from shared.config import get_settings
from shared.logging_config import setup_logging

LOGGER = logging.getLogger(__name__)

# Services to monitor
SERVICES = [
    {"name": "ollama", "url": "http://localhost:11434", "type": "http"},
    {"name": "aiops-gateway", "url": "http://localhost:8000/health", "type": "http"},
    {"name": "redis", "url": "redis://localhost:6379", "type": "redis"},
    {"name": "qdrant", "url": "http://localhost:6333/healthz", "type": "http"},
    {"name": "postgres", "url": "postgresql://pap:pap_secret@localhost:5432/pap_db", "type": "postgres"},
    {"name": "n8n", "url": "http://localhost:5678/healthz", "type": "http"},
]


class HealthChecker:
    """Check health of various services."""

    async def check_http(self, url: str, timeout: float = 5.0) -> bool:
        try:
            import httpx
            async with httpx.AsyncClient(timeout=timeout) as client:
                resp = await client.get(url)
                return resp.status_code < 500
        except Exception:
            return False

    async def check_redis(self, url: str) -> bool:
        try:
            import redis
            r = redis.from_url(url)
            return r.ping()
        except Exception:
            return False

    async def check_postgres(self, dsn: str) -> bool:
        try:
            import asyncpg
            conn = await asyncpg.connect(dsn)
            await conn.close()
            return True
        except Exception:
            return False

    async def check(self, service: dict) -> bool:
        stype = service.get("type", "http")
        if stype == "http":
            return await self.check_http(service["url"])
        elif stype == "redis":
            return await self.check_redis(service["url"])
        elif stype == "postgres":
            return await self.check_postgres(service["url"])
        return False


class SelfHealer:
    """Auto-heal failed services."""

    def __init__(self, max_failures: int = 3, restart_cooldown: int = 300):
        self.max_failures = max_failures
        self.restart_cooldown = restart_cooldown
        self.failure_counts: Dict[str, int] = {}
        self.last_restart: Dict[str, float] = {}
        self.checker = HealthChecker()

    async def restart_service(self, name: str) -> bool:
        """Restart a Docker service."""
        now = time.time()
        if name in self.last_restart and (now - self.last_restart[name]) < self.restart_cooldown:
            LOGGER.info(f"Service {name} restart cooldown active")
            return False

        LOGGER.warning(f"🔄 Restarting service: {name}")
        try:
            result = subprocess.run(
                ["docker", "compose", "restart", name],
                capture_output=True,
                text=True,
                cwd=os.path.dirname(os.path.dirname(__file__)),
            )
            if result.returncode == 0:
                LOGGER.info(f"✅ Service {name} restarted successfully")
                self.last_restart[name] = now
                self.failure_counts[name] = 0
                return True
            else:
                LOGGER.error(f"❌ Failed to restart {name}: {result.stderr}")
                return False
        except Exception as e:
            LOGGER.error(f"❌ Exception restarting {name}: {e}")
            return False

    async def notify_slack(self, message: str) -> bool:
        """Send Slack alert."""
        webhook = get_settings().slack_webhook_url
        if not webhook:
            LOGGER.warning("No SLACK_WEBHOOK_URL configured, skipping notification")
            return False
        try:
            import httpx
            async with httpx.AsyncClient() as client:
                resp = await client.post(webhook, json={"text": message}, timeout=10.0)
                return resp.status_code == 200
        except Exception as e:
            LOGGER.error(f"Slack notification failed: {e}")
            return False

    async def monitor_loop(self, interval: int = 60):
        """Main monitoring loop."""
        LOGGER.info(f"🩺 Self-healing monitor started. Checking every {interval}s")
        while True:
            failed_services = []
            for svc in SERVICES:
                name = svc["name"]
                healthy = await self.checker.check(svc)
                if healthy:
                    if self.failure_counts.get(name, 0) > 0:
                        LOGGER.info(f"✅ Service {name} is back healthy")
                    self.failure_counts[name] = 0
                else:
                    self.failure_counts[name] = self.failure_counts.get(name, 0) + 1
                    LOGGER.warning(f"❌ Service {name} unhealthy (failure {self.failure_counts[name]}/{self.max_failures})")
                    if self.failure_counts[name] >= self.max_failures:
                        failed_services.append(name)
                        await self.restart_service(name)

            if failed_services:
                msg = (
                    f"🚨 *Self-Healing Alert*\n"
                    f"Services restarted: {', '.join(failed_services)}\n"
                    f"Timestamp: {datetime.now().isoformat()}"
                )
                await self.notify_slack(msg)

            await asyncio.sleep(interval)

    async def run_once(self):
        """Run single health check pass."""
        results = {}
        for svc in SERVICES:
            healthy = await self.checker.check(svc)
            results[svc["name"]] = "healthy" if healthy else "unhealthy"
            status = "✅" if healthy else "❌"
            print(f"{status} {svc['name']}: {results[svc['name']]}")
        return results


async def main():
    parser = argparse.ArgumentParser(description="Self-healing monitor for PAP")
    parser.add_argument("--daemon", action="store_true", help="Run continuously")
    parser.add_argument("--interval", type=int, default=60, help="Check interval in seconds")
    parser.add_argument("--max-failures", type=int, default=3, help="Max failures before restart")
    args = parser.parse_args()

    setup_logging(level="INFO")
    healer = SelfHealer(max_failures=args.max_failures)

    if args.daemon:
        await healer.monitor_loop(interval=args.interval)
    else:
        await healer.run_once()


if __name__ == "__main__":
    asyncio.run(main())
