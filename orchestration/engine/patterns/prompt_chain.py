"""Pattern: Prompt Chaining.

Output của bước trước = Input của bước sau.
Tạo chuỗi các prompt liên tiếp nhau.
"""
from typing import Any, Dict, List
from dataclasses import dataclass
from .base import BasePattern


@dataclass
class PromptChainConfig:
    """Config cho prompt_chain pattern."""
    template: str = ""
    variables: List[str] = None
    max_iterations: int = 10
    stop_condition: str = ""


class PromptChain(BasePattern):
    """Thực hiện prompt chaining."""

    def __init__(self, config: PromptChainConfig):
        super().__init__(config)
        self.config = config

    def execute(self, inputs: Dict[str, Any]) -> Dict[str, Any]:
        """Thực hiện prompt chaining."""
        result = {}
        current_input = inputs

        for i in range(self.config.max_iterations):
            # Render prompt với current_input
            prompt = self.config.template.format(**current_input)

            # Gọi LLM (sử dụng self.llm)
            response = self.llm.invoke(prompt)

            # Lưu kết quả
            step_output_key = f"step_{i}"
            result[step_output_key] = response

            # Cập nhật current_input cho bước tiếp theo
            current_input = {"previous_output": response, **current_input}

            # Kiểm tra stop_condition
            if self.config.stop_condition and self._check_stop_condition(
                response, self.config.stop_condition
            ):
                break

        return result

    def _check_stop_condition(self, output: str, condition: str) -> bool:
        """Kiểm tra stop condition."""
        # Đơn giản: kiểm tra nếu output chứa condition
        return condition in output