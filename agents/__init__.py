"""Agent implementations exposed by the Personal AI Platform package."""

from .base import BaseAgent
from .all_agents import (
    ChatAgent,
    CodeAgent,
    CodeReviewerAgent,
    CustomerSupportAgent,
    DataAgent,
    DevOpsAgent,
    EmailAgent,
    MarketingAgent,
    MonitoringAgent,
    OutlineAgent,
    PlannerAgent,
    PromptEngineeringAgent,
    RAGAgent,
    ReportAgent,
    ResearchAgent,
    SEOAgent,
    SocialAgent,
    SummaryAgent,
    TestAgent,
    VideoAgent,
    WorkflowAgent,
    WriterAgent,
)
from .image_agent import ImageAgent
from .slack_approval_agent import SlackApprovalAgent
from .vector_rag import (
    TextChunker,
    EmbeddingFunction,
    QKVVectorStore,
    RetrievalResult,
    QKVVector,
    TextChunk,
    ContextualRetrievalIndexer,
    get_vector_store,
    get_contextual_indexer,
)
from .recursive_decomposition import (
    RecursiveDecompositionEngine,
    DecompositionStrategy,
    SubProblem,
    DecompositionResult,
    get_decomposition_engine,
)
from .mcp_bridge import (
    MCPBridge,
    MCPTool,
    MCPServer,
    MCPToolRegistry,
    LocalToolExecutor,
    get_mcp_bridge,
)
from .context_assembly import (
    ContextAssemblyPipeline,
    Instruction,
    AssembledContext,
    EvaluationResult,
    MemoryEntry,
    get_context_pipeline,
)
from .root_agent import (
    RootAgent,
    QueryRewriter,
    SearchPlanner,
    RAGRetrievalAgent,
    SubAgentCoordinator,
    IterativeImprover,
    get_root_agent,
)
from .synthesis_agent import (
    SynthesisResearchAgent,
    EvidenceQualityChecker,
    DraftBuilder,
    CitationFormatter,
    get_synthesis_agent,
)

__all__ = [
    # Base
    "BaseAgent",
    # Standard Agents
    "ChatAgent",
    "CodeAgent",
    "CodeReviewerAgent",
    "CustomerSupportAgent",
    "DataAgent",
    "DevOpsAgent",
    "EmailAgent",
    "ImageAgent",
    "MarketingAgent",
    "MonitoringAgent",
    "OutlineAgent",
    "PlannerAgent",
    "PromptEngineeringAgent",
    "RAGAgent",
    "ReportAgent",
    "ResearchAgent",
    "SEOAgent",
    "SlackApprovalAgent",
    "SocialAgent",
    "SummaryAgent",
    "TestAgent",
    "VideoAgent",
    "WorkflowAgent",
    "WriterAgent",
    # Vector RAG
    "TextChunker",
    "EmbeddingFunction",
    "QKVVectorStore",
    "RetrievalResult",
    "QKVVector",
    "TextChunk",
    "ContextualRetrievalIndexer",
    "get_vector_store",
    "get_contextual_indexer",
    # Recursive Decomposition
    "RecursiveDecompositionEngine",
    "DecompositionStrategy",
    "SubProblem",
    "DecompositionResult",
    "get_decomposition_engine",
    # MCP Bridge
    "MCPBridge",
    "MCPTool",
    "MCPServer",
    "MCPToolRegistry",
    "LocalToolExecutor",
    "get_mcp_bridge",
    # Context Assembly
    "ContextAssemblyPipeline",
    "Instruction",
    "AssembledContext",
    "EvaluationResult",
    "MemoryEntry",
    "get_context_pipeline",
    # Root Agent
    "RootAgent",
    "QueryRewriter",
    "SearchPlanner",
    "RAGRetrievalAgent",
    "SubAgentCoordinator",
    "IterativeImprover",
    "get_root_agent",
    # Synthesis Agent
    "SynthesisResearchAgent",
    "EvidenceQualityChecker",
    "DraftBuilder",
    "CitationFormatter",
    "get_synthesis_agent",
]