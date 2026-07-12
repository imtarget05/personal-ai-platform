"""
Personal AI Platform - Workflow Engine

5 Core Patterns:
1. Prompt Chaining    - Output step trước = Input step sau
2. Routing            - Phân loại đầu vào → nhánh chuyên biệt
3. Parallelization    - Chạy song song → gộp kết quả
4. Orchestrator-Workers - Model trung tâm bẻ nhỏ → giao thợ → tổng hợp
5. Evaluator-Optimizer - Model viết → Model chấm → lặp đến khi đạt
"""
from .engine import WorkflowEngine
from .patterns import (
    PromptChain,
    Router,
    Parallelizer,
    OrchestratorWorkers,
    EvaluatorOptimizer,
)
from .definitions import WorkflowDefinition, StepDefinition

__all__ = [
    "WorkflowEngine",
    "PromptChain",
    "Router",
    "Parallelizer",
    "OrchestratorWorkers",
    "EvaluatorOptimizer",
    "WorkflowDefinition",
    "StepDefinition",
]