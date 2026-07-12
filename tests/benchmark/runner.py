from __future__ import annotations

import time
from typing import Any, Dict

from tests.benchmark.core import grade, format_report
from tests.benchmark.llm import MockLLMRouter


class AgentBenchmarkRunner:
    def __init__(self, router=None):
        self.router = router or MockLLMRouter()

    async def run_scenario(self, *, scenario: str, agent_name: str, prompt: str, system_prompt: str | None = None, context: Dict[str, Any] | None = None) -> Dict[str, Any]:
        context = context or {}
        context.setdefault("scenario", scenario)
        context.setdefault("agent", agent_name)
        start = time.time()
        result = await self.router.generate(prompt=prompt, model=None, system_prompt=system_prompt)
        latency = time.time() - start + result.get("latency", 0)
        text = result.get("text", "")
        evaluated = grade(text, context, latency)
        return {
            "scenario": evaluated.scenario,
            "agent": evaluated.agent,
            "passed": evaluated.passed,
            "total_score": evaluated.total_score,
            "max_score": evaluated.max_score,
            "pct": evaluated.total_score / max(1, evaluated.max_score) * 100,
            "output": text,
            "report": format_report(evaluated),
            "criteria": [{"name": c.name, "score": c.score, "max": c.max_score, "note": c.note} for c in evaluated.criteria],
        }

    async def close(self) -> None:
        await self.router.close()
