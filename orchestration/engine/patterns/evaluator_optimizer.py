"""Pattern: Evaluator-Optimizer.

Một model tạo kết quả (Generator).
Một model chấm điểm và đưa ra feedback (Evaluator).
Vòng lặp chạy cho đến khi đạt yêu cầu hoặc hết số lần lặp.
"""
import json
from typing import Any, Dict
from dataclasses import dataclass
from .base import BasePattern

@dataclass
class EvaluatorOptimizerConfig:
    # Prompt cho generator. Có thể dùng {feedback} từ lần lặp trước.
    generator_prompt: str = ""
    # Prompt cho evaluator. Phải chứa {generation}. Trả về JSON { "pass": true/false, "feedback": "..." }
    evaluator_prompt: str = ""
    max_iterations: int = 3

class EvaluatorOptimizer(BasePattern):
    """Evaluator-Optimizer pattern."""

    def __init__(self, config: EvaluatorOptimizerConfig):
        super().__init__(config)
        self.config = config

    def execute(self, inputs: Dict[str, Any]) -> Dict[str, Any]:
        """Lặp giữa Generate và Evaluate."""
        
        history = []
        current_feedback = "None (Initial generation)"
        final_generation = None
        is_pass = False
        
        for i in range(self.config.max_iterations):
            # 1. Generate
            gen_inputs = {**inputs, "feedback": current_feedback}
            gen_prompt = self.config.generator_prompt.format(**gen_inputs)
            
            generation = self.llm.invoke(gen_prompt)
            final_generation = generation
            
            # 2. Evaluate
            eval_inputs = {**inputs, "generation": generation}
            eval_prompt = self.config.evaluator_prompt.format(**eval_inputs)
            eval_prompt += "\n\nReturn ONLY a JSON object with a boolean 'pass' and a string 'feedback'."
            
            evaluation = self.llm.invoke(eval_prompt)
            
            # 3. Parse evaluation
            try:
                if "```json" in evaluation:
                    evaluation = evaluation.split("```json")[1].split("```")[0].strip()
                elif "```" in evaluation:
                    evaluation = evaluation.split("```")[1].split("```")[0].strip()
                    
                eval_data = json.loads(evaluation)
                is_pass = bool(eval_data.get("pass", False))
                current_feedback = eval_data.get("feedback", "No feedback provided.")
            except Exception as e:
                # Fallback nếu parse fail
                is_pass = False
                current_feedback = f"Evaluation parse failed: {e}. Raw eval: {evaluation}"
                eval_data = {"pass": False, "error": str(e), "raw": evaluation}
                
            # Log history
            history.append({
                "iteration": i + 1,
                "generation": generation,
                "evaluation": eval_data
            })
            
            # 4. Check stop condition
            if is_pass:
                break
                
        return {
            "final_generation": final_generation,
            "is_pass": is_pass,
            "iterations": len(history),
            "history": history,
            "original_inputs": inputs
        }