"""Pattern: Orchestrator-Workers.

Một model trung tâm bẻ nhỏ việc giao cho các model thợ rồi tổng hợp.
Phù hợp cho các task phức tạp nhưng có thể chia để trị linh hoạt.
"""
import json
from typing import Any, Dict, List
from dataclasses import dataclass
from .base import BasePattern
from .parallelizer import Parallelizer, ParallelTask, ParallelizerConfig

@dataclass
class OrchestratorWorkersConfig:
    # Prompt cho orchestrator để phân tích và sinh ra danh sách sub-tasks.
    # Phải chứa {input} và yêu cầu trả về mảng JSON các task { "name": "...", "instruction": "..." }.
    orchestrator_prompt: str = ""
    
    # Template chung cho các worker. Phải chứa {instruction} (từ orchestrator) và {input}.
    worker_prompt_template: str = "Execute this task: {instruction}\n\nContext:\n{input}"
    
    # Prompt để tổng hợp kết quả. Biến {task_outputs} sẽ chứa chuỗi kết quả.
    synthesizer_prompt: str = ""
    max_workers: int = 4

class OrchestratorWorkers(BasePattern):
    """Orchestrator-Workers pattern."""

    def __init__(self, config: OrchestratorWorkersConfig):
        super().__init__(config)
        self.config = config

    def execute(self, inputs: Dict[str, Any]) -> Dict[str, Any]:
        """Thực thi phân rã động và giao việc."""
        
        # 1. Orchestrate (Breakdown)
        orch_prompt = self.config.orchestrator_prompt.format(**inputs)
        orch_prompt += "\n\nReturn ONLY a JSON list of objects, each with 'name' and 'instruction' string fields."
        
        try:
            orch_response = self.llm.invoke(orch_prompt)
            
            # Extract JSON list
            if "```json" in orch_response:
                orch_response = orch_response.split("```json")[1].split("```")[0].strip()
            elif "```" in orch_response:
                orch_response = orch_response.split("```")[1].split("```")[0].strip()
                
            task_definitions = json.loads(orch_response)
            if not isinstance(task_definitions, list):
                raise ValueError("Orchestrator did not return a list.")
                
        except Exception as e:
            return {
                "error": f"Orchestration failed: {e}",
                "original_inputs": inputs
            }
            
        # 2. Prepare Workers
        parallel_tasks = []
        for task_def in task_definitions:
            name = task_def.get("name", "unnamed_task")
            instruction = task_def.get("instruction", "")
            
            # Pre-format the worker template with the instruction
            prompt_template = self.config.worker_prompt_template.replace("{instruction}", instruction)
            
            parallel_tasks.append(ParallelTask(name=name, prompt_template=prompt_template))
            
        # 3. Execute Workers & Synthesize (Reuse Parallelizer)
        parallel_config = ParallelizerConfig(
            tasks=parallel_tasks,
            aggregator_prompt=self.config.synthesizer_prompt,
            max_workers=self.config.max_workers
        )
        
        parallelizer = Parallelizer(parallel_config)
        parallelizer.set_llm(self.llm)
        
        parallel_result = parallelizer.execute(inputs)
        
        return {
            "orchestration_plan": task_definitions,
            "worker_results": parallel_result.get("task_results", {}),
            "final_synthesis": parallel_result.get("aggregated_output", None),
            "original_inputs": inputs
        }