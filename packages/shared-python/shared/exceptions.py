"""Custom exceptions for Personal AI Platform."""


class PAPError(Exception):
    """Base exception for all PAP errors."""
    pass


class ConfigError(PAPError):
    """Raised when configuration is invalid or missing."""
    pass


class LLMError(PAPError):
    """Raised when LLM call fails."""
    def __init__(self, message: str, model: str = None, status_code: int = None):
        super().__init__(message)
        self.model = model
        self.status_code = status_code


class RAGError(PAPError):
    """Raised when RAG operation fails."""
    pass


class AgentError(PAPError):
    """Raised when agent execution fails."""
    pass


class GuardrailError(PAPError):
    """Raised when guardrail blocks content."""
    def __init__(self, message: str, reason: str = None):
        super().__init__(message)
        self.reason = reason


class ApprovalError(PAPError):
    """Raised when approval workflow fails."""
    pass


class WorkflowError(PAPError):
    """Raised when workflow engine fails."""
    pass
