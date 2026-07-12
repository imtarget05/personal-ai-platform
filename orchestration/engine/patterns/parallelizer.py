"""Pattern: Parallelization.

Chạy song song nhiều sub-tasks và sau đó gộp kết quả lại (fan-out / fan-in).
"""
import concurrent.futures
from typing import Any, Dict, List
from dataclasses import dataclass
from .base import BasePattern

@dataclass
class ParallelTask:
    name: str
    prompt_template: str

@dataclass
class ParallelizerConfig:
    tasks: List[ParallelTask]
    # Prompt để tổng hợp kết quả. Biến {task_outputs} sẽ chứa chuỗi kết quả của các tasks.
    aggregator_prompt: str = ""
    max_workers: int = 4

class Parallelizer(BasePattern):
    """Parallelizer pattern: Fan-out to multiple tasks, then fan-in."""

    def __init__(self, config: ParallelizerConfig):
        super().__init__(config)
        self.config = config

    def execute(self, inputs: Dict[str, Any]) -> Dict[str, Any]:
        """Thực thi song song."""
        
        task_results = {}
        
        # 1. Fan-out
        with concurrent.futures.ThreadPoolExecutor(max_workers=self.config.max_workers) as executor:
            future_to_task = {}
            for task in self.config.tasks:
                prompt = task.prompt_template.format(**inputs)
                future = executor.submit(self.llm.invoke, prompt)
                future_to_task[future] = task.name
                
            for future in concurrent.futures.as_completed(future_to_task):
                task_name = future_to_task[future]
                try:
                    result = future.result()
                    task_results[task_name] = result
                except Exception as exc:
                    task_results[task_name] = f"Error: {exc}"
                    
        # 2. Fan-in (Aggregation)
        aggregated_output = None
        if self.config.aggregator_prompt:
            # Prepare task_outputs string
            formatted_outputs = "\n\n".join([
                f"--- Task: {name} ---\n{output}" 
                for name, output in task_results.items()
            ])
            
            agg_inputs = {**inputs, "task_outputs": formatted_outputs}
            
            try:
                agg_prompt = self.config.aggregator_prompt.format(**agg_inputs)
                aggregated_output = self.llm.invoke(agg_prompt)
            except KeyError as e:
                # Fallback if aggregator_prompt misses variables
                aggregated_output = f"Aggregation formatting error: {e}"
                
        return {
            "task_results": task_results,
            "aggregated_output": aggregated_output,
            "original_inputs": inputs
        }