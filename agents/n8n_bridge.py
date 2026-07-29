"""N8N Bridge — connects orchestrator plan to n8n workflows with real-time streaming."""
from __future__ import annotations

import asyncio
import logging
LOGGER = logging.getLogger(__name__)
import json
import time
from typing import Any, AsyncGenerator, Dict, Optional

from .n8n_client import N8NClient
from .workflow_templates import MatchedTemplate, WorkflowTemplateMatcher


class N8NBridge:
    """Dispatch orchestrator plans to n8n workflows and stream status back via SSE."""

    def __init__(self, n8n_url: str = "http://localhost:5678", api_key: Optional[str] = None):
        self.client = N8NClient(base_url=n8n_url, api_key=api_key)
        self.matcher = WorkflowTemplateMatcher()
        self._executions: Dict[str, Dict[str, Any]] = {}

    async def dispatch(self, plan) -> Dict[str, Any]:
        """Match plan to template and trigger n8n workflow."""
        matched = self.matcher.match(plan)
        if matched is None:
            return {"status": "no_template", "plan": plan.original_request if hasattr(plan, "original_request") else str(plan)}

        tmpl = matched.template
        payload = self._build_payload(plan, matched)

        execution_id = f"exec_{int(time.time() * 1000)}"
        self._executions[execution_id] = {
            "execution_id": execution_id,
            "template_id": tmpl.id,
            "status": "running",
            "nodes": {},
            "result": None,
            "started_at": time.time(),
            "n8n_url": f"http://localhost:5678/execution/{execution_id}",
        }

        # Trigger via webhook (preferred) or REST API
        try:
            if tmpl.webhook_path:
                await self.client.trigger_webhook(tmpl.webhook_path, payload)
            else:
                await self.client.execute_workflow(tmpl.id, payload)
        except Exception as e:
            self._executions[execution_id]["status"] = "error"
            self._executions[execution_id]["error"] = str(e)

        # Start polling in background
        asyncio.create_task(self._poll_execution(execution_id, tmpl))
        return {"execution_id": execution_id, "template_id": tmpl.id, "status": "running", "n8n_url": self._executions[execution_id]["n8n_url"]}

    def _build_payload(self, plan, matched: MatchedTemplate) -> Dict[str, Any]:
        tasks = getattr(plan, "sub_tasks", [])
        return {
            "category": matched.template.id,
            "inputs": {
                "original_request": getattr(plan, "original_request", ""),
                "intent": getattr(plan, "intent", ""),
                "sub_tasks": [
                    {"agent": getattr(t, "agent_name", ""), "prompt": getattr(t, "prompt", "")}
                    for t in tasks
                ],
            },
            "node_mapping": matched.node_mapping,
        }

    async def _poll_execution(self, execution_id: str, tmpl):
        """Poll n8n execution and update internal state for SSE streaming."""
        while True:
            try:
                status = await self.client.get_execution(execution_id)
                nodes = self._parse_node_status(status)
                self._executions[execution_id]["nodes"] = nodes
                if status.get("status") in ("success", "error", "canceled"):
                    self._executions[execution_id]["status"] = status["status"]
                    self._executions[execution_id]["result"] = status.get("data", {}).get("result")
                    break
            except Exception:
                pass
            await asyncio.sleep(1)

    def _parse_node_status(self, exec_data: Dict) -> Dict[str, Dict]:
        nodes = {}
        for node_name, node_data in exec_data.get("data", {}).get("executionData", {}).get("nodes", {}).items():
            nodes[node_name] = {
                "status": node_data.get("status", "unknown"),
                "duration": node_data.get("duration", 0),
                "output": node_data.get("output", ""),
            }
        return nodes

    async def stream(self, execution_id: str) -> AsyncGenerator[Dict[str, Any], None]:
        """Yield SSE events for a workflow execution."""
        exec_record = self._executions.get(execution_id)
        if not exec_record:
            yield {"type": "error", "error": "Execution not found"}
            return

        yield {"type": "workflow_start", "execution_id": execution_id, "template_id": exec_record["template_id"]}

        last_nodes = set()
        while exec_record["status"] in ("running", "queued"):
            current_nodes = set(exec_record["nodes"].keys())
            new_nodes = current_nodes - last_nodes
            for node in new_nodes:
                yield {"type": "node_update", "node_id": node, "status": exec_record["nodes"][node]["status"], "duration": exec_record["nodes"][node].get("duration", 0)}
            last_nodes = current_nodes
            await asyncio.sleep(0.5)

        # Final event
        if exec_record["status"] == "success":
            yield {"type": "final", "result": exec_record["result"], "n8n_url": exec_record["n8n_url"]}
        else:
            yield {"type": "error", "error": exec_record.get("error", "Workflow failed")}

    async def callback(
        self,
        execution_id: str,
        node_id: str,
        input_data: Any = "",
        action: str = "default",
        input_dict: Optional[Dict[str, Any]] = None,
        callback_url: str = "",
    ) -> Dict[str, Any]:
        """Handle AI subtask callback from n8n — execute via orchestrator and return result.
        Also calls callback_url to resume n8n execution with HMAC signature."""
        from .orchestrator import get_orchestrator
        import httpx
        import hmac as _hmac
        import hashlib as _hashlib
        import os as _os

        orch = get_orchestrator()
        # Use input_dict if provided (structured), else fall back to input_data string
        task_input = input_dict if input_dict else {"text": input_data}
        result = await orch.handle(str(task_input.get("text", input_data)), session_id=execution_id)

        response = {
            "execution_id": execution_id,
            "node_id": node_id,
            "action": action,
            "result": result.final_output,
            "model_used": result.model_used,
            "status": "done",
            "completed_at": time.time(),
        }

        # Store result in Redis for poll() to merge
        try:
            from shared.redis_client import get_redis
            redis = await get_redis()
            await redis.set(
                f"n8n:callback:{execution_id}:{node_id}",
                json.dumps(response),
                ex=3600,
            )
        except Exception:
            pass

        # Call callback_url to resume n8n execution (with HMAC signature)
        if callback_url:
            secret = os.getenv("N8N_CALLBACK_SECRET", "default-secret-change-me")
            signature = _hmac.new(secret.encode(), execution_id.encode(), _hashlib.sha256).hexdigest()
            try:
                async with httpx.AsyncClient(timeout=30) as client:
                    await client.post(callback_url, json={"data": result.final_output}, headers={
                        "X-N8N-Signature": signature,
                        "X-N8N-Execution-Id": execution_id,
                    })
            except Exception as e:
                LOGGER.warning(f"Callback resume failed for {execution_id}: {e}")

        return response

    async def list_executions(self) -> list:
        return [{"execution_id": k, **{k2: v2 for k2, v2 in v.items() if k2 != "nodes"}} for k, v in self._executions.items()]


# ═══════════════════════════════════════════════════════════════
# State Persistence & Recovery
# ═══════════════════════════════════════════════════════════════

class ExecutionTracker:
    """Track workflow execution state with persistence for recovery."""

    def __init__(self, execution_id: str, workflow_id: str, plan=None, template_id: str = ""):
        self.execution_id = execution_id
        self.workflow_id = workflow_id
        self.template_id = template_id
        self.plan = plan.to_dict() if plan and hasattr(plan, "to_dict") else (plan if isinstance(plan, dict) else {})
        self.status = "running"
        self.node_statuses: Dict[str, Dict[str, Any]] = {}
        self.created_at = time.time()
        self.updated_at = time.time()

    def update_node(self, node_id: str, status: str, output: Any = None, duration: float = 0):
        self.node_statuses[node_id] = {
            "status": status,
            "output": output,
            "duration": duration,
            "updated_at": time.time(),
        }
        self.updated_at = time.time()

    def finish(self, status: str, result: Any = None):
        self.status = status
        self.node_statuses["_final"] = {"status": status, "output": result}
        self.updated_at = time.time()

    def to_dict(self) -> dict:
        return {
            "execution_id": self.execution_id,
            "workflow_id": self.workflow_id,
            "template_id": self.template_id,
            "plan": self.plan,
            "status": self.status,
            "node_statuses": self.node_statuses,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }

    @classmethod
    async def save(cls, tracker: "ExecutionTracker"):
        """Persist tracker to Redis."""
        try:
            from shared.redis_client import get_redis
            redis = await get_redis()
            await redis.set(
                f"n8n:execution:{tracker.execution_id}",
                json.dumps(tracker.to_dict()),
                ex=7200,  # 2h TTL
            )
        except Exception:
            pass

    @classmethod
    async def recover_all(cls):
        """Recover all running executions on bridge restart."""
        try:
            from shared.redis_client import get_redis
            redis = await get_redis()
            keys = await redis.keys("n8n:execution:*")
            trackers = []
            for key in keys:
                raw = await redis.get(key)
                if raw:
                    data = json.loads(raw)
                    t = cls(
                        execution_id=data["execution_id"],
                        workflow_id=data["workflow_id"],
                        template_id=data.get("template_id", ""),
                    )
                    t.status = data.get("status", "running")
                    t.node_statuses = data.get("node_statuses", {})
                    t.plan = data.get("plan", {})
                    t.created_at = data.get("created_at", time.time())
                    t.updated_at = data.get("updated_at", time.time())
                    trackers.append(t)
            return trackers
        except Exception:
            return []
