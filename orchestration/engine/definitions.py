"""
Workflow & Step definitions - DSL cho workflow engine.
Mỗi workflow là DAG các steps, mỗi step thuộc 1 pattern.
"""
from __future__ import annotations
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable


class StepType(str, Enum):
    """5 core patterns + fallback to AI Agent."""
    PROMPT_CHAIN = "prompt_chain"
    ROUTER = "router"
    PARALLEL = "parallel"
    ORCHESTRATOR_WORKERS = "orchestrator_workers"
    EVALUATOR_OPTIMIZER = "evaluator_optimizer"
    AI_AGENT = "ai_agent"  # Delegate cho AI Agent khi phức tạp


class StepStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"


@dataclass
class StepDefinition:
    """Định nghĩa 1 bước trong workflow."""
    id: str
    name: str
    step_type: StepType
    config: dict[str, Any] = field(default_factory=dict)
    # Prompt template cho prompt_chain step
    prompt_template: str = ""
    # Input keys từ các step trước (để resolve dependencies)
    depends_on: list[str] = field(default_factory=list)
    # Output key mà step này produce
    output_key: str = ""
    # Điều kiện để skip step (optional)
    skip_if: str = ""
    # Fallback: nếu step thường fail → delegate AI Agent
    fallback_to_agent: bool = False
    # Agent name để delegate (khi fallback_to_agent=True)
    agent_id: str = ""
    # Max retries
    max_retries: int = 2
    # Timeout seconds
    timeout_seconds: int = 120
    # Custom transform function (Python dotted path)
    transform_fn: str = ""


@dataclass
class WorkflowDefinition:
    """Định nghĩa 1 workflow hoàn chỉnh."""
    id: str
    name: str
    description: str
    steps: list[StepDefinition] = field(default_factory=list)
    # Global config
    default_model: str = "ollama/qwen2.5"
    fallback_model: str = "openai/gpt-4o"
    max_iterations: int = 10
    # Metadata
    tags: list[str] = field(default_factory=list)
    author: str = "personal-ai-platform"
    version: str = "1.0.0"

    def get_step(self, step_id: str) -> StepDefinition | None:
        for s in self.steps:
            if s.id == step_id:
                return s
        return None

    def get_roots(self) -> list[StepDefinition]:
        """Steps không có dependencies → chạy đầu tiên."""
        return [s for s in self.steps if not s.depends_on]

    def get_dependents(self, step_id: str) -> list[StepDefinition]:
        """Steps phụ thuộc vào step_id."""
        return [s for s in self.steps if step_id in s.depends_on]


@dataclass
class StepResult:
    """Kết quả của 1 step."""
    step_id: str
    status: StepStatus
    output: Any = None
    error: str = ""
    duration_ms: float = 0
    retries: int = 0
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class WorkflowResult:
    """Kết quả của toàn bộ workflow."""
    workflow_id: str
    status: StepStatus
    step_results: dict[str, StepResult] = field(default_factory=dict)
    final_output: Any = None
    total_duration_ms: float = 0
    logs: list[str] = field(default_factory=list)