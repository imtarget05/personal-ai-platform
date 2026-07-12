"""Pattern: Router.

Phân loại đầu vào → đưa vào đúng nhánh chuyên biệt.
Dùng cho các task có tính phân loại rõ ràng (intent classification).
"""
import json
from typing import Any, Dict, List
from dataclasses import dataclass
from .base import BasePattern

@dataclass
class RouteDefinition:
    name: str
    description: str
    prompt_template: str = ""

@dataclass
class RouterConfig:
    routes: List[RouteDefinition]
    default_route: str = "default"
    # Prompt template cho classifier. Phải chứa {input} và yêu cầu trả về JSON.
    classifier_prompt: str = ""

class Router(BasePattern):
    """Router pattern: Classify then execute specific route."""

    def __init__(self, config: RouterConfig):
        super().__init__(config)
        self.config = config

    def execute(self, inputs: Dict[str, Any]) -> Dict[str, Any]:
        """Phân loại và thực thi nhánh tương ứng."""
        
        # 1. Phân loại
        route_name = self._classify(inputs)
        
        # 2. Tìm route
        selected_route = None
        for r in self.config.routes:
            if r.name == route_name:
                selected_route = r
                break
                
        if not selected_route:
            # Fallback to default route if explicitly defined in routes
            selected_route = next((r for r in self.config.routes if r.name == self.config.default_route), None)
            route_name = self.config.default_route
            
        # 3. Thực thi route (nếu có template)
        route_output = None
        if selected_route and selected_route.prompt_template:
            route_prompt = selected_route.prompt_template.format(**inputs)
            route_output = self.llm.invoke(route_prompt)
            
        return {
            "selected_route": route_name,
            "route_output": route_output,
            "original_inputs": inputs
        }
        
    def _classify(self, inputs: Dict[str, Any]) -> str:
        """Dùng LLM để phân loại."""
        if not self.config.classifier_prompt:
            return self.config.default_route
            
        prompt = self.config.classifier_prompt.format(**inputs)
        # Bổ sung yêu cầu JSON để dễ parse
        prompt += "\n\nReturn ONLY a JSON object with a single key 'route' containing the selected route name."
        
        try:
            response = self.llm.invoke(prompt)
            # Basic JSON extraction
            if "```json" in response:
                response = response.split("```json")[1].split("```")[0].strip()
            elif "```" in response:
                response = response.split("```")[1].split("```")[0].strip()
                
            data = json.loads(response)
            return data.get("route", self.config.default_route)
        except Exception:
            return self.config.default_route