"""Workflow Engine - Orchestrator trung tâm chạy các DAG steps."""
import time
import logging
from typing import Any, Dict
from dataclasses import asdict

from .definitions import (
    WorkflowDefinition,
    StepDefinition,
    WorkflowResult,
    StepResult,
    StepStatus,
    StepType
)

from .patterns import (
    PromptChain,
    Router,
    Parallelizer,
    OrchestratorWorkers,
    EvaluatorOptimizer
)

logger = logging.getLogger(__name__)

class WorkflowEngine:
    """Thực thi một WorkflowDefinition theo cấu trúc DAG."""

    def __init__(self, llm_factory: Any, agent_factory: Any = None):
        """
        Args:
            llm_factory: Callable/Object tạo ra LLM instance (dựa trên model_name).
            agent_factory: Callable/Object để gọi AI Agent khi delegate.
        """
        self.llm_factory = llm_factory
        self.agent_factory = agent_factory

    def execute(self, workflow: WorkflowDefinition, initial_inputs: Dict[str, Any]) -> WorkflowResult:
        """Chạy toàn bộ workflow."""
        start_time = time.time()
        
        result = WorkflowResult(
            workflow_id=workflow.id,
            status=StepStatus.RUNNING
        )
        
        # State lưu trữ output của các step (dùng cho depends_on)
        state = {"_initial": initial_inputs}
        
        # Sắp xếp topology để chạy (Topological Sort)
        # Giả định DAG không có cycle.
        ordered_steps = self._topological_sort(workflow)
        
        for step in ordered_steps:
            step_start = time.time()
            step_res = StepResult(step_id=step.id, status=StepStatus.RUNNING)
            
            try:
                # 1. Resolve inputs
                inputs = self._resolve_inputs(step, state, initial_inputs)
                
                # 2. Check skip_if (chưa implement eval logic, tạm skip nếu cần)
                if step.skip_if:
                    # Logic evaluate skip_if (thường dùng simple eval hoặc LLM eval nhanh)
                    # Ở đây giả định luôn chạy
                    pass
                    
                # 3. Thực thi pattern
                pattern_instance = self._create_pattern(step, workflow.default_model)
                step_output = pattern_instance.execute(inputs)
                
                # 4. Transform output (nếu có config) - bỏ qua trong bản đơn giản
                
                # 5. Lưu vào state
                output_key = step.output_key or step.id
                state[output_key] = step_output
                
                # 6. Update step result
                step_res.status = StepStatus.COMPLETED
                step_res.output = step_output
                
            except Exception as e:
                logger.error(f"Error executing step {step.id}: {e}")
                
                # Fallback to AI Agent
                if step.fallback_to_agent and self.agent_factory:
                    logger.info(f"Fallback to AI Agent '{step.agent_id}' for step {step.id}")
                    try:
                        agent = self.agent_factory(step.agent_id)
                        agent_output = agent.execute(inputs)
                        
                        output_key = step.output_key or step.id
                        state[output_key] = agent_output
                        
                        step_res.status = StepStatus.COMPLETED
                        step_res.output = agent_output
                        step_res.metadata["fallback_used"] = True
                    except Exception as fallback_e:
                        step_res.status = StepStatus.FAILED
                        step_res.error = f"Step failed: {e}. Fallback failed: {fallback_e}"
                        result.status = StepStatus.FAILED
                        break
                else:
                    step_res.status = StepStatus.FAILED
                    step_res.error = str(e)
                    result.status = StepStatus.FAILED
                    break
                    
            finally:
                step_res.duration_ms = (time.time() - step_start) * 1000
                result.step_results[step.id] = step_res

        # Set final output (lấy từ step cuối cùng chạy thành công hoặc tùy custom logic)
        if result.status != StepStatus.FAILED:
            result.status = StepStatus.COMPLETED
            if ordered_steps:
                last_step = ordered_steps[-1]
                last_key = last_step.output_key or last_step.id
                result.final_output = state.get(last_key)

        result.total_duration_ms = (time.time() - start_time) * 1000
        return result

    def _resolve_inputs(self, step: StepDefinition, state: Dict[str, Any], initial: Dict[str, Any]) -> Dict[str, Any]:
        """Gom input từ initial và output của các step phụ thuộc."""
        inputs = dict(initial)
        for dep in step.depends_on:
            if dep in state:
                # Merge dictionary nếu output là dict, hoặc assign trực tiếp
                if isinstance(state[dep], dict):
                    inputs.update(state[dep])
                else:
                    inputs[dep] = state[dep]
        return inputs

    def _create_pattern(self, step: StepDefinition, default_model: str) -> Any:
        """Tạo instance của pattern tương ứng với step."""
        
        # Get LLM instance cho step này
        model_name = step.config.get("model", default_model)
        llm = self.llm_factory(model_name)
        
        pattern = None
        if step.step_type == StepType.PROMPT_CHAIN:
            from .patterns.prompt_chain import PromptChainConfig
            config = PromptChainConfig(**step.config)
            pattern = PromptChain(config)
            
        elif step.step_type == StepType.ROUTER:
            from .patterns.router import RouterConfig, RouteDefinition
            # Convert raw dict to RouteDefinition
            raw_routes = step.config.get("routes", [])
            routes = [RouteDefinition(**r) for r in raw_routes]
            config = RouterConfig(routes=routes, **{k:v for k,v in step.config.items() if k != "routes"})
            pattern = Router(config)
            
        elif step.step_type == StepType.PARALLEL:
            from .patterns.parallelizer import ParallelizerConfig, ParallelTask
            raw_tasks = step.config.get("tasks", [])
            tasks = [ParallelTask(**t) for t in raw_tasks]
            config = ParallelizerConfig(tasks=tasks, **{k:v for k,v in step.config.items() if k != "tasks"})
            pattern = Parallelizer(config)
            
        elif step.step_type == StepType.ORCHESTRATOR_WORKERS:
            from .patterns.orchestrator_workers import OrchestratorWorkersConfig
            config = OrchestratorWorkersConfig(**step.config)
            pattern = OrchestratorWorkers(config)
            
        elif step.step_type == StepType.EVALUATOR_OPTIMIZER:
            from .patterns.evaluator_optimizer import EvaluatorOptimizerConfig
            config = EvaluatorOptimizerConfig(**step.config)
            pattern = EvaluatorOptimizer(config)
            
        else:
            raise ValueError(f"Unsupported pattern type: {step.step_type}")
            
        pattern.set_llm(llm)
        return pattern

    def _topological_sort(self, workflow: WorkflowDefinition) -> list[StepDefinition]:
        """Sắp xếp các bước theo đồ thị phụ thuộc (Kahn's algorithm)."""
        in_degree = {s.id: 0 for s in workflow.steps}
        adj_list = {s.id: [] for s in workflow.steps}
        step_map = {s.id: s for s in workflow.steps}

        for step in workflow.steps:
            for dep in step.depends_on:
                if dep in adj_list:
                    adj_list[dep].append(step.id)
                    in_degree[step.id] += 1

        queue = [s_id for s_id, degree in in_degree.items() if degree == 0]
        sorted_steps = []

        while queue:
            curr_id = queue.pop(0)
            sorted_steps.append(step_map[curr_id])

            for neighbor in adj_list[curr_id]:
                in_degree[neighbor] -= 1
                if in_degree[neighbor] == 0:
                    queue.append(neighbor)

        if len(sorted_steps) != len(workflow.steps):
            raise ValueError("Cycle detected in workflow dependencies")

        return sorted_steps