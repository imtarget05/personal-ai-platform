"""Base class for all workflow patterns."""
from typing import Any, Dict
from dataclasses import dataclass

class BasePattern:
    """Base class for all workflow patterns."""
    
    def __init__(self, config: Any):
        self.config = config
        self.llm = None # Will be injected by WorkflowEngine
        
    def set_llm(self, llm: Any):
        """Inject LLM instance."""
        self.llm = llm

    def execute(self, inputs: Dict[str, Any]) -> Dict[str, Any]:
        """Thực thi pattern."""
        raise NotImplementedError("Must be implemented by subclasses")