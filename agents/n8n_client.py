"""HTTP client for n8n REST API."""
from __future__ import annotations

import os
from typing import Any, Dict, List, Optional
import httpx


class N8NClient:
    def __init__(self, base_url: str = "http://localhost:5678", api_key: str | None = None):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key or os.getenv("N8N_API_KEY")
        self.headers = {"Content-Type": "application/json"}
        if self.api_key:
            self.headers["Authorization"] = f"Bearer {self.api_key}"

    async def list_workflows(self) -> List[Dict[str, Any]]:
        """List available n8n workflows."""
        async with httpx.AsyncClient(base_url=self.base_url, headers=self.headers, timeout=10) as client:
            resp = await client.get("/api/v1/workflows")
            resp.raise_for_status()
            data = resp.json()
            return data.get("data", []) if isinstance(data, dict) else data

    async def trigger_webhook(self, path: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Trigger n8n via webhook path."""
        async with httpx.AsyncClient(base_url=self.base_url, headers=self.headers, timeout=10) as client:
            resp = await client.post(f"/webhook/{path}", json=payload)
            resp.raise_for_status()
            return resp.json()

    async def execute_workflow(self, workflow_id: str, inputs: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Execute a workflow by ID via n8n REST API."""
        async with httpx.AsyncClient(base_url=self.base_url, headers=self.headers, timeout=10) as client:
            resp = await client.post(f"/api/v1/workflows/{workflow_id}/execute", json=inputs or {})
            resp.raise_for_status()
            return resp.json()

    async def get_execution(self, execution_id: str) -> Dict[str, Any]:
        """Poll execution status."""
        async with httpx.AsyncClient(base_url=self.base_url, headers=self.headers, timeout=10) as client:
            resp = await client.get(f"/api/v1/executions/{execution_id}")
            resp.raise_for_status()
            return resp.json()

    async def post_callback(self, execution_id: str, node_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        """External hook callback back into n8n if supported."""
        async with httpx.AsyncClient(base_url=self.base_url, headers=self.headers, timeout=10) as client:
            resp = await client.post("/webhook/n8n-callback", json={**payload, "execution_id": execution_id, "node_id": node_id})
            resp.raise_for_status()
            return resp.json()


class N8nUnavailableError(Exception):
    """Raised when n8n is unreachable or circuit breaker is open."""
    pass


class N8nCircuitBreaker:
    """Circuit breaker for n8n API calls."""
    def __init__(self, threshold: int = 3, reset_timeout: float = 60.0):
        self.failure_count = 0
        self.threshold = threshold
        self.reset_timeout = reset_timeout
        self.last_failure = 0.0
        self.state = "closed"  # closed / open / half-open

    async def call(self, fn, *args, **kwargs):
        if self.state == "open":
            if time.time() - self.last_failure > self.reset_timeout:
                self.state = "half-open"
            else:
                raise N8nUnavailableError(f"Circuit breaker open (n8n unreachable)")

        try:
            result = await fn(*args, **kwargs)
            if self.state == "half-open":
                self.state = "closed"
                self.failure_count = 0
            return result
        except Exception as e:
            self.failure_count += 1
            self.last_failure = time.time()
            if self.failure_count >= self.threshold:
                self.state = "open"
            raise

# Add time import
import time
