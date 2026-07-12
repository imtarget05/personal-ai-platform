"""LANE 2 - AI AGENTS: Plan → Act → Observe → Reflect loop with Memory & Tools."""
from typing import List, Any
import logging

class AgenticMemory:
    """Short-term working + Long-term semantic + Long-term episodic memory."""
    def __init__(self):
        self.short_term_working: List[str] = []
        self.long_term_semantic: dict = {}
        self.long_term_episodic: List[dict] = []

    def read(self, query: str) -> str:
        return f"Memory context for: {query}"

    def write(self, data: str):
        self.short_term_working.append(data)
        self.long_term_episodic.append({"event": data, "type": "working"})


class AutonomousAgent:
    """Closed-loop AI Agent with Task Planner → Tool Execution → Observation → Reflection."""

    def __init__(self, name: str, llm, tools: List[Any]):
        self.name = name
        self.llm = llm
        self.tools = tools
        self.memory = AgenticMemory()
        self.logger = logging.getLogger(name)

    def execute_task(self, goal: str) -> List[Any]:
        self.logger.info("[%s] Goal: %s", self.name, goal)
        plan = self._plan(goal)
        results = []
        for step in plan:
            result = self._act(step)
            observation = self._observe(result)
            self.memory.write(f"Step={step} Obs={observation}")
            reflection = self._reflect(observation)
            if "FAIL" in reflection:
                self.logger.warning("Reflection FAIL -> re-planning")
                break
            results.append(result)
        return results

    def _plan(self, goal: str) -> List[str]:
        return [f"Step 1 for '{goal}'", f"Step 2 for '{goal}'"]

    def _act(self, step: str) -> Any:
        return f"Executed tool for: {step}"

    def _observe(self, result: Any) -> str:
        return f"Environment: {result}"

    def _reflect(self, observation: str) -> str:
        return "OK" if "Error" not in observation else "FAIL: retry"