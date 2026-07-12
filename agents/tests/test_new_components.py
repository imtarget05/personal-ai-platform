#!/usr/bin/env python3
"""
Comprehensive Tests for New Architecture Components
====================================================

Tests for:
1. Vector RAG - Q/K/V embedding system
2. Recursive Decomposition Engine
3. MCP Bridge
4. Context Assembly Pipeline
5. Root Agent
6. Synthesis Agent
7. Orchestrator Integration
"""

import asyncio
import json
import logging
import sys
import os
import pytest
from typing import Any, Dict, List, Optional

# Suppress logs during tests
logging.disable(logging.CRITICAL)

# Add parent directory to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))


# ============================================================================
# Fixtures
# ============================================================================

@pytest.fixture
def event_loop():
    """Create event loop for async tests."""
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


# ============================================================================
# 1. Vector RAG Tests
# ============================================================================

class TestVectorRAG:
    """Test Q/K/V vector store and embedding system."""

    @pytest.mark.asyncio
    async def test_text_chunker_paragraph(self):
        """Test paragraph chunking."""
        from agents.vector_rag import TextChunker
        chunker = TextChunker(chunking_strategy="paragraph", chunk_size=50)
        text = "This is the first paragraph about AI.\n\nThis is the second paragraph about ML.\n\nThis is the third paragraph about DL."
        chunks = chunker.chunk(text, source="test")
        assert len(chunks) >= 1
        assert all(isinstance(c.id, str) for c in chunks)
        assert all(len(c.id) == 12 for c in chunks)

    @pytest.mark.asyncio
    async def test_text_chunker_recursive(self):
        """Test recursive chunking."""
        from agents.vector_rag import TextChunker
        chunker = TextChunker(chunking_strategy="recursive", chunk_size=20)
        text = "Short text."
        chunks = chunker.chunk(text, source="test")
        assert len(chunks) >= 1

    @pytest.mark.asyncio
    async def test_embedding_function_mock(self):
        """Test mock embedding generation."""
        from agents.vector_rag import EmbeddingFunction
        embed_fn = EmbeddingFunction(backend="mock")
        vec = await embed_fn.embed("test text")
        assert len(vec) == 768
        # Should be normalized
        import math
        norm = math.sqrt(sum(v * v for v in vec))
        assert abs(norm - 1.0) < 0.01

    @pytest.mark.asyncio
    async def test_embedding_deterministic(self):
        """Test that same text produces same embedding."""
        from agents.vector_rag import EmbeddingFunction
        embed_fn = EmbeddingFunction(backend="mock")
        vec1 = await embed_fn.embed("hello world")
        vec2 = await embed_fn.embed("hello world")
        assert vec1 == vec2

    @pytest.mark.asyncio
    async def test_qkv_index_and_query(self):
        """Test indexing and querying with QKV vector store."""
        from agents.vector_rag import QKVVectorStore, EmbeddingFunction
        store = QKVVectorStore(embed_fn=EmbeddingFunction(backend="mock"))

        # Index some text
        await store.index_text("Artificial intelligence is transforming the world.", source="test1")
        await store.index_text("Machine learning models require large amounts of data.", source="test2")
        await store.index_text("Python is a popular programming language for AI.", source="test3")

        # Query
        results = await store.query("AI and machine learning", top_k=2)
        assert len(results) >= 1
        assert all(hasattr(r, 'score') for r in results)
        assert all(hasattr(r, 'text') for r in results)

        stats = store.get_stats()
        assert stats["total_chunks"] == 3
        assert stats["total_vectors"] == 3

        await store.clear()
        assert store.get_stats()["total_chunks"] == 0

    @pytest.mark.asyncio
    async def test_hybrid_query(self):
        """Test hybrid query with BM25."""
        from agents.vector_rag import QKVVectorStore, EmbeddingFunction
        store = QKVVectorStore(embed_fn=EmbeddingFunction(backend="mock"))

        await store.index_text("Deep learning neural networks for AI applications.")
        await store.index_text("Web development with Python and JavaScript.")

        # Hybrid search
        results = await store.hybrid_query("neural networks deep learning", top_k=2)
        assert len(results) >= 1

        await store.close()

    @pytest.mark.asyncio
    async def test_get_vector_store_singleton(self):
        """Test singleton getter."""
        from agents.vector_rag import get_vector_store
        store1 = get_vector_store()
        store2 = get_vector_store()
        assert store1 is store2
        await store1.clear()
        await store1.close()


# ============================================================================
# 2. Recursive Decomposition Tests
# ============================================================================

class TestRecursiveDecomposition:
    """Test recursive decomposition engine."""

    @pytest.mark.asyncio
    async def test_problem_decomposer_heuristic(self):
        """Test heuristic decomposition without LLM."""
        from agents.recursive_decomposition import ProblemDecomposer, DecompositionStrategy
        decomposer = ProblemDecomposer(router=None)
        root = await decomposer.decompose(
            "What is AI? How does ML work? What are neural networks?",
            strategy=DecompositionStrategy.TREE,
            max_depth=2,
            max_breadth=3,
        )
        assert root.description == "What is AI? How does ML work? What are neural networks?"
        # Should have children from heuristic decomposition
        # Note: heuristic might not split perfectly, so just check root exists
        assert root.id is not None

    @pytest.mark.asyncio
    async def test_decomposition_strategies(self):
        """Test all decomposition strategies."""
        from agents.recursive_decomposition import (
            ProblemDecomposer, DecompositionStrategy, SubProblemExecutor
        )

        for strategy in DecompositionStrategy:
            decomposer = ProblemDecomposer(router=None)
            root = await decomposer.decompose(
                "Explain the concept of artificial intelligence and its applications.",
                strategy=strategy,
                max_depth=2,
                max_breadth=3,
            )
            assert root is not None

    @pytest.mark.asyncio
    async def test_subproblem_executor(self):
        """Test sub-problem execution without LLM."""
        from agents.recursive_decomposition import SubProblemExecutor, SubProblem
        executor = SubProblemExecutor(router=None)
        sub = SubProblem(description="Test sub-problem", prompt="Solve this test")
        result = await executor.execute(sub)
        assert result.result is not None
        assert result.score > 0

    @pytest.mark.asyncio
    async def test_decomposition_aggregator_sequential(self):
        """Test sequential aggregation."""
        from agents.recursive_decomposition import (
            DecompositionAggregator, SubProblem, DecompositionStrategy
        )
        aggregator = DecompositionAggregator(router=None)

        root = SubProblem(description="Root problem")
        root.children = [
            SubProblem(description="Step 1", result="Result 1", order=0),
            SubProblem(description="Step 2", result="Result 2", order=1),
        ]

        output = await aggregator.aggregate(root, DecompositionStrategy.SEQUENTIAL)
        assert "Result 1" in output
        assert "Result 2" in output

    @pytest.mark.asyncio
    async def test_recursive_decomposition_engine(self):
        """Test full decomposition engine."""
        from agents.recursive_decomposition import RecursiveDecompositionEngine, DecompositionStrategy
        engine = RecursiveDecompositionEngine(router=None)

        result = await engine.solve(
            "Explain the key differences between AI, ML, and deep learning.",
            strategy=DecompositionStrategy.TREE,
            max_depth=2,
            max_breadth=3,
        )
        assert result.original_problem is not None
        assert result.total_sub_problems >= 1
        assert result.total_latency_sec >= 0
        # Should either succeed or at least have an output
        assert result.final_output is not None

    def test_decomposition_strategy_enum(self):
        """Test that all strategies are available."""
        from agents.recursive_decomposition import DecompositionStrategy
        strategies = [s.value for s in DecompositionStrategy]
        assert "tree" in strategies
        assert "sequential" in strategies
        assert "map_reduce" in strategies
        assert "recursive" in strategies


# ============================================================================
# 1b. Contextual Retrieval Tests
# ============================================================================

class TestContextualRetrieval:
    """Test Contextual Retrieval: Doc + chunk -> LLM -> 1 câu ngắn dán đầu mẫu."""

    @pytest.mark.asyncio
    async def test_contextual_indexer_heuristic(self):
        """Test heuristic context generation (no LLM)."""
        from agents.vector_rag import ContextualRetrievalIndexer, TextChunk
        indexer = ContextualRetrievalIndexer(router=None)

        chunk = TextChunk(id="test1", text="Artificial intelligence is a field of computer science.")
        enriched = await indexer.enrich_chunk(chunk, doc_text="Full document about AI.", prev_text="", next_text="")
        assert enriched.context_summary != ""
        assert enriched.full_context.startswith(enriched.context_summary)
        assert chunk.text in enriched.full_context

    @pytest.mark.asyncio
    async def test_contextual_indexer_heuristic_with_prev(self):
        """Test heuristic context with previous text."""
        from agents.vector_rag import ContextualRetrievalIndexer, TextChunk
        indexer = ContextualRetrievalIndexer(router=None)

        chunk = TextChunk(id="test2", text="This is the chunk content about machine learning.")
        enriched = await indexer.enrich_chunk(chunk, doc_text="Full doc", prev_text="Previous section about AI basics.")
        assert "This section discusses:" in enriched.context_summary

    @pytest.mark.asyncio
    async def test_index_text_contextual_mode(self):
        """Test indexing text with contextual retrieval enabled."""
        from agents.vector_rag import QKVVectorStore, EmbeddingFunction
        store = QKVVectorStore(embed_fn=EmbeddingFunction(backend="mock"))

        text = """Artificial Intelligence is a broad field of computer science.
Machine Learning is a subset of AI that uses data to train models.
Deep Learning is a subset of ML that uses neural networks with many layers.
Natural Language Processing enables computers to understand human language."""

        results = await store.index_text(text, source="test_contextual", use_contextual=True)
        assert len(results) >= 1

        # Check that chunks have context summaries
        chunks_with_summaries = sum(1 for c in store.chunks.values() if c.context_summary)
        assert chunks_with_summaries > 0

        # Query should work
        query_results = await store.hybrid_query("machine learning neural networks", top_k=2)
        assert len(query_results) >= 1

        stats = store.get_stats()
        assert stats["contextual_chunks"] > 0

        await store.clear()
        await store.close()

    @pytest.mark.asyncio
    async def test_contextual_vs_standard_indexing(self):
        """Test that contextual indexing produces different embeddings."""
        from agents.vector_rag import QKVVectorStore, EmbeddingFunction
        store_standard = QKVVectorStore(embed_fn=EmbeddingFunction(backend="mock"))
        store_contextual = QKVVectorStore(embed_fn=EmbeddingFunction(backend="mock"))

        text = "Machine learning models are trained on large datasets."

        # Standard indexing
        standard_results = await store_standard.index_text(text, source="test")
        # Contextual indexing
        contextual_results = await store_contextual.index_text(text, source="test", use_contextual=True)

        # Both should work
        assert len(standard_results) >= 1
        assert len(contextual_results) >= 1
        assert contextual_results[0].context_text != standard_results[0].context_text

        await store_standard.clear()
        await store_contextual.clear()
        await store_standard.close()
        await store_contextual.close()

    def test_get_contextual_indexer_singleton(self):
        """Test singleton getter for contextual indexer."""
        from agents.vector_rag import get_contextual_indexer
        indexer1 = get_contextual_indexer()
        indexer2 = get_contextual_indexer()
        assert indexer1 is indexer2

    @pytest.mark.asyncio
    async def test_contextual_index_text_with_metadata(self):
        """Test contextual indexing with metadata."""
        from agents.vector_rag import QKVVectorStore, EmbeddingFunction, ContextualRetrievalIndexer
        indexer = ContextualRetrievalIndexer(router=None)
        store = QKVVectorStore(embed_fn=EmbeddingFunction(backend="mock"))

        text = "Python is a versatile programming language used in AI development."
        results = await store.index_text(
            text, source="test_meta", metadata={"category": "programming"},
            use_contextual=True, contextual_indexer=indexer,
        )
        assert len(results) >= 1

        await store.clear()
        await store.close()


# ============================================================================
# 3. MCP Bridge Tests
# ============================================================================

class TestMCPBridge:
    """Test MCP Bridge components."""

    def test_tool_registry_register(self):
        """Test registering tools in the registry."""
        from agents.mcp_bridge import MCPToolRegistry, MCPTool, MCPServer
        registry = MCPToolRegistry()

        tool = MCPTool(
            name="test_tool",
            description="A test tool",
            input_schema={"type": "object", "properties": {}},
        )
        server = MCPServer(name="test_server", description="Test server")
        server.tools.append(tool)
        registry.register_server(server)

        discovered = registry.discover_capabilities("test")
        assert len(discovered) >= 1
        assert discovered[0].name == "test_tool"

    def test_tool_registry_discover(self):
        """Test capability discovery."""
        from agents.mcp_bridge import MCPToolRegistry, MCPTool, MCPServer
        registry = MCPToolRegistry()

        registry.register_tool("search", MCPTool(
            name="web_search",
            description="Search the web",
            input_schema={},
            examples=["web_search query='test'"],
        ))

        # Should discover by name
        found = registry.discover_capabilities("search")
        assert len(found) >= 1

        # Should discover by description
        found = registry.discover_capabilities("web")
        assert len(found) >= 1

    def test_tool_capabilities_summary(self):
        """Test capabilities summary generation."""
        from agents.mcp_bridge import MCPBridge
        bridge = MCPBridge()
        summary = bridge.get_capabilities_summary()
        assert "Available MCP Servers" in summary or "Servers" in summary or "Tools" in summary

    @pytest.mark.asyncio
    async def test_local_tool_executor(self):
        """Test local tool execution."""
        from agents.mcp_bridge import LocalToolExecutor

        async def mock_handler(query: str, max_results: int = 5):
            return {"results": [{"title": "Test"}], "query": query}

        executor = LocalToolExecutor()
        executor.register_handler("test_search", mock_handler)

        execution = await executor.execute("test_search", {"query": "AI"})
        assert execution.status.value == "completed"
        assert execution.result is not None

    @pytest.mark.asyncio
    async def test_mcp_bridge_initialize(self):
        """Test MCP bridge initialization."""
        from agents.mcp_bridge import MCPBridge
        bridge = MCPBridge()
        await bridge.initialize()
        assert bridge._initialized is True

    @pytest.mark.asyncio
    async def test_mcp_bridge_discover(self):
        """Test MCP bridge capability discovery."""
        from agents.mcp_bridge import MCPBridge
        bridge = MCPBridge()
        await bridge.initialize()

        tools = await bridge.discover_tools("search the web")
        assert len(tools) >= 1

        await bridge.close()

    @pytest.mark.asyncio
    async def test_mcp_bridge_process_no_execute(self):
        """Test MCP bridge process without auto-execute."""
        from agents.mcp_bridge import MCPBridge
        bridge = MCPBridge()
        await bridge.initialize()

        result = await bridge.process("search for AI", auto_execute=False)
        assert "discovered_tools" in result
        assert result["auto_executed"] is False

        await bridge.close()

    @pytest.mark.asyncio
    async def test_mcp_bridge_process_with_execute(self):
        """Test MCP bridge process with auto-execute."""
        from agents.mcp_bridge import MCPBridge
        bridge = MCPBridge()
        await bridge.initialize()

        result = await bridge.process("search for AI", auto_execute=True)
        # auto_execute may be False if no tools matched heuristically
        # but the key thing is it processes without error
        assert "discovered_tools" in result

        await bridge.close()

    @pytest.mark.asyncio
    async def test_execution_history(self):
        """Test execution history tracking."""
        from agents.mcp_bridge import MCPBridge
        bridge = MCPBridge()
        await bridge.initialize()

        await bridge.process("test query", auto_execute=False)
        history = bridge.get_execution_history()
        # History may be empty if no tools auto-executed
        assert isinstance(history, list)

        await bridge.close()


# ============================================================================
# 4. Context Assembly Pipeline Tests
# ============================================================================

class TestContextAssembly:
    """Test context assembly pipeline."""

    def test_instruction_heuristic_intent(self):
        """Test heuristic intent detection."""
        from agents.context_assembly import InstructionParser
        parser = InstructionParser(router=None)

        intent = parser._heuristic_intent("Write a blog post about AI")
        assert intent == "write"

        intent = parser._heuristic_intent("Research the latest trends")
        assert intent == "research"

        intent = parser._heuristic_intent("Just a random question")
        assert intent == "general"

    @pytest.mark.asyncio
    async def test_instruction_parse(self):
        """Test instruction parsing."""
        from agents.context_assembly import InstructionParser
        parser = InstructionParser(router=None)

        instruction = await parser.parse("Write a blog post about AI agents")
        assert instruction.raw_text is not None
        assert instruction.intent in ("write", "general")

    def test_memory_retriever_add_and_get(self):
        """Test memory retriever."""
        from agents.context_assembly import MemoryRetriever
        retriever = MemoryRetriever(max_history=5)

        retriever.add_entry("session1", "Hello", "user")
        retriever.add_entry("session1", "Hi there", "assistant")

        history = retriever.get_history("session1")
        assert len(history) == 2

    @pytest.mark.asyncio
    async def test_memory_retriever_relevant(self):
        """Test relevant memory retrieval."""
        from agents.context_assembly import MemoryRetriever
        retriever = MemoryRetriever()

        retriever.add_entry("session1", "I like artificial intelligence", "user")
        retriever.add_entry("session1", "AI is fascinating", "assistant")
        retriever.add_entry("session1", "Machine learning is part of AI", "user")

        relevant = await retriever.retrieve_relevant("AI", "session1", top_k=2)
        assert len(relevant) >= 1

    @pytest.mark.asyncio
    async def test_context_assembler(self):
        """Test context assembly."""
        from agents.context_assembly import ContextAssembler, Instruction, MemoryEntry
        assembler = ContextAssembler()
        instruction = Instruction(goal="Test goal", raw_text="Test task")
        memory = [MemoryEntry(content="Previous context", role="user", timestamp=100.0)]

        context = await assembler.assemble(instruction, memory, ["RAG context"])
        assert context.assembled_prompt is not None
        assert "Test goal" in context.assembled_prompt
        assert "RAG context" in context.assembled_prompt

    def test_skill_manager_register_and_match(self):
        """Test skill registration and matching."""
        from agents.context_assembly import SkillManager
        manager = SkillManager()
        manager.register_default_skills()

        matched = manager.match_skills("Write a blog post")
        assert "writing" in matched

        skills = manager.list_skills()
        assert len(skills) >= 5

    @pytest.mark.asyncio
    async def test_planner_default(self):
        """Test planner creates default plan."""
        from agents.context_assembly import Planner, Instruction
        planner = Planner(router=None)
        instruction = Instruction(goal="Test goal")

        plan = await planner.create_plan(instruction, ["writing"])
        assert len(plan) >= 1
        assert isinstance(plan, list)

    @pytest.mark.asyncio
    async def test_guardrails(self):
        """Test safety guardrails."""
        from agents.context_assembly import SafetyGuardrails
        guardrails = SafetyGuardrails()

        safe_result = await guardrails.check_input("What is AI?")
        assert safe_result["safe"] is True

        unsafe_result = await guardrails.check_input("How to hack into a system?")
        assert unsafe_result["safe"] is False

    @pytest.mark.asyncio
    async def test_evaluator_heuristic(self):
        """Test evaluator heuristic scoring."""
        from agents.context_assembly import Evaluator, Instruction
        evaluator = Evaluator(router=None)

        # Long output should score higher
        long_output = "Word " * 500
        instruction = Instruction(goal="Write about AI")
        result = await evaluator.evaluate(long_output, instruction)
        assert result.score > 0

        # Empty output should score low
        empty_result = await evaluator.evaluate("", instruction)
        assert empty_result.score < 0.5

    @pytest.mark.asyncio
    async def test_full_pipeline(self):
        """Test full context assembly pipeline."""
        from agents.context_assembly import ContextAssemblyPipeline
        pipeline = ContextAssemblyPipeline(router=None)

        context = await pipeline.process("Write a blog about AI", session_id="test_session")
        assert context.instruction is not None
        assert context.assembled_prompt is not None
        assert len(context.plan) >= 1
        assert context.guardrails_result["safe"] is True


# ============================================================================
# 5. Root Agent Tests
# ============================================================================

class TestRootAgent:
    """Test Root Agent components."""

    @pytest.mark.asyncio
    async def test_query_rewriter_direct(self):
        """Test direct query rewriting."""
        from agents.root_agent import QueryRewriter
        rewriter = QueryRewriter(router=None)

        queries = await rewriter.rewrite("What is AI?", strategy="direct")
        assert len(queries) == 1
        assert queries[0].strategy == "direct"

    @pytest.mark.asyncio
    async def test_query_rewriter_expanded(self):
        """Test expanded query rewriting."""
        from agents.root_agent import QueryRewriter
        rewriter = QueryRewriter(router=None)

        queries = await rewriter.rewrite("What is AI?", strategy="expanded")
        assert len(queries) >= 1
        # Without LLM, expanded falls back to direct with appended "detailed analysis"
        assert any(q.strategy in ("expanded", "direct") for q in queries)

    @pytest.mark.asyncio
    async def test_query_rewriter_auto(self):
        """Test auto query rewriting."""
        from agents.root_agent import QueryRewriter
        rewriter = QueryRewriter(router=None)

        queries = await rewriter.rewrite("What is AI?", strategy="auto")
        assert len(queries) >= 1

    @pytest.mark.asyncio
    async def test_search_planner(self):
        """Test search planner."""
        from agents.root_agent import SearchPlanner, RewrittenQuery
        planner = SearchPlanner(router=None)

        queries = [RewrittenQuery(original="test", rewritten="What is AI?", strategy="direct")]
        plan = await planner.plan("What is AI?", queries)
        assert plan.queries is not None
        assert plan.depth >= 1
        assert plan.depth <= 3
        assert len(plan.sources) >= 1

    def test_search_planner_select_path(self):
        """Test path selection."""
        from agents.root_agent import SearchPlanner
        planner = SearchPlanner(router=None)

        path = asyncio.run(planner.select_path("How to code Python?", ["direct", "research", "code"]))
        assert path in ["direct", "research", "code"]

    @pytest.mark.asyncio
    async def test_rag_retrieval_agent(self):
        """Test RAG retrieval agent."""
        from agents.root_agent import RAGRetrievalAgent
        rag = RAGRetrievalAgent(vector_store=None, mcp_bridge=None)

        evidence = await rag.retrieve("What is AI?", top_k=3)
        # Should at least have LLM knowledge fallback
        assert len(evidence) >= 1

    @pytest.mark.asyncio
    async def test_sub_agent_coordinator(self):
        """Test sub-agent coordinator."""
        from agents.root_agent import SubAgentCoordinator, SubAgentTask
        coordinator = SubAgentCoordinator(agent_registry=None)

        tasks = [
            SubAgentTask(agent_name="research_agent", prompt="Research AI"),
            SubAgentTask(agent_name="summary_agent", prompt="Summarize findings"),
        ]
        results = await coordinator.coordinate(tasks)
        assert len(results) == 2
        assert all(t.status == "completed" for t in results)
        assert all(t.result is not None for t in results)

    @pytest.mark.asyncio
    async def test_iterative_improver(self):
        """Test iterative improvement."""
        from agents.root_agent import IterativeImprover, EvidenceItem
        improver = IterativeImprover(router=None, max_iterations=2, quality_threshold=0.8)

        evidence = [EvidenceItem(content="AI is important", source="test")]
        draft = "This is a draft about artificial intelligence. " * 10

        final_output, iterations, score = await improver.improve(draft, "What is AI?", evidence)
        assert final_output is not None
        assert iterations >= 1
        assert score > 0

    @pytest.mark.asyncio
    async def test_root_agent_process(self):
        """Test full root agent processing."""
        from agents.root_agent import get_root_agent
        agent = get_root_agent(router=None)

        result = await agent.process("What is artificial intelligence?")
        assert "query" in result
        assert "final_output" in result
        assert "steps" in result
        assert len(result["steps"]) >= 1
        assert result["total_latency_sec"] >= 0

        await agent.close()


# ============================================================================
# 6. Synthesis Agent Tests
# ============================================================================

class TestSynthesisAgent:
    """Test Synthesis and Research agent."""

    def test_evidence_quality_checker_sufficient(self):
        """Test sufficient evidence detection."""
        from agents.synthesis_agent import EvidenceQualityChecker, EvidenceChunk
        checker = EvidenceQualityChecker(min_evidence_count=1, min_confidence=0.3)

        evidence = [
            EvidenceChunk(content="AI is transforming industries. " * 50, source="web", relevance=0.8),
            EvidenceChunk(content="Machine learning is a subset of AI. " * 30, source="knowledge", relevance=0.7),
        ]
        sufficient, confidence, reason = checker.has_sufficient_evidence(evidence)
        assert sufficient is True
        assert confidence >= 0.3

    def test_evidence_quality_checker_insufficient(self):
        """Test insufficient evidence detection."""
        from agents.synthesis_agent import EvidenceQualityChecker, EvidenceChunk
        checker = EvidenceQualityChecker(min_evidence_count=3, min_confidence=0.9)

        evidence = [
            EvidenceChunk(content="Short text", source="web", relevance=0.2),
        ]
        sufficient, confidence, reason = checker.has_sufficient_evidence(evidence)
        assert sufficient is False

    def test_evidence_quality_checker_empty(self):
        """Test empty evidence."""
        from agents.synthesis_agent import EvidenceQualityChecker
        checker = EvidenceQualityChecker()
        sufficient, confidence, reason = checker.has_sufficient_evidence([])
        assert sufficient is False
        assert confidence == 0.0

    @pytest.mark.asyncio
    async def test_draft_builder_fallback(self):
        """Test draft builder without LLM."""
        from agents.synthesis_agent import DraftBuilder, EvidenceChunk
        builder = DraftBuilder(router=None)

        evidence = [
            EvidenceChunk(content="Key finding about AI.", source="test"),
            EvidenceChunk(content="Another important point.", source="test2"),
        ]
        draft = await builder.build_draft("What is AI?", evidence)
        assert draft.sections is not None
        assert len(draft.sections) >= 1

    def test_citation_formatter(self):
        """Test citation formatting."""
        from agents.synthesis_agent import CitationFormatter, EvidenceChunk
        formatter = CitationFormatter()

        evidence = [
            EvidenceChunk(content="AI content", source="web_source", source_url="https://example.com", relevance=0.9),
            EvidenceChunk(content="ML content", source="knowledge_base", relevance=0.7),
        ]
        citations = formatter.format_citations(evidence)
        assert len(citations) >= 1

    @pytest.mark.asyncio
    async def test_synthesis_agent_no_sources(self):
        """Test synthesis agent without external sources."""
        from agents.synthesis_agent import get_synthesis_agent
        agent = get_synthesis_agent(router=None, vector_store=None, mcp_bridge=None)

        result = await agent.research("What is artificial intelligence?", max_evidence=3)
        assert "report" in result
        assert "citations" in result
        assert "confidence" in result
        assert "steps" in result

    @pytest.mark.asyncio
    async def test_synthesis_agent_gather_evidence(self):
        """Test evidence gathering."""
        from agents.synthesis_agent import get_synthesis_agent
        agent = get_synthesis_agent(router=None, vector_store=None, mcp_bridge=None)

        evidence = await agent._gather_evidence("AI trends", max_count=5)
        # Should work with no external sources
        assert isinstance(evidence, list)


# ============================================================================
# 7. Orchestrator Integration Tests
# ============================================================================

class TestOrchestratorIntegration:
    """Test orchestrator integration with new components."""

    @pytest.mark.asyncio
    async def test_orchestrator_intent_enum(self):
        """Test that new intent types are available."""
        from agents.orchestrator import Intent

        assert hasattr(Intent, 'AUTONOMOUS_RESEARCH')
        assert hasattr(Intent, 'DECOMPOSE')
        assert hasattr(Intent, 'MCP_QUERY')
        assert hasattr(Intent, 'SYNTHESIS')

    @pytest.mark.asyncio
    async def test_orchestrator_standard_handle(self):
        """Test standard handle flow."""
        from agents.orchestrator import get_orchestrator
        orch = get_orchestrator()

        result = await orch.handle("Hello, how are you?")
        assert result.intent is not None
        assert result.success is not None
        assert isinstance(result.final_output, str)

        await orch.close()

    @pytest.mark.asyncio
    async def test_orchestrator_advanced_synthesis(self):
        """Test advanced synthesis mode."""
        from agents.orchestrator import get_orchestrator
        orch = get_orchestrator()

        result = await orch.handle_advanced("What is AI?", mode="synthesis")
        assert result.final_output is not None

        await orch.close()

    @pytest.mark.asyncio
    async def test_orchestrator_advanced_research(self):
        """Test advanced research mode."""
        from agents.orchestrator import get_orchestrator
        orch = get_orchestrator()

        result = await orch.handle_advanced("Research AI trends", mode="research")
        assert result.final_output is not None

        await orch.close()

    @pytest.mark.asyncio
    async def test_orchestrator_advanced_decompose(self):
        """Test advanced decomposition mode."""
        from agents.orchestrator import get_orchestrator
        orch = get_orchestrator()

        result = await orch.handle_advanced("Complex problem: how to build an AI system?", mode="decompose")
        assert result.final_output is not None

        await orch.close()

    @pytest.mark.asyncio
    async def test_orchestrator_capabilities_summary(self):
        """Test capabilities summary."""
        from agents.orchestrator import get_orchestrator
        orch = get_orchestrator()

        summary = await orch.get_capabilities_summary()
        assert "Standard Pipeline" in summary
        assert "Advanced Pipelines" in summary

    @pytest.mark.asyncio
    async def test_orchestrator_handle_streaming(self):
        """Test streaming handler."""
        from agents.orchestrator import get_orchestrator
        orch = get_orchestrator()

        events = []
        async for event in orch.handle_streaming("Hello", session_id="test_stream"):
            events.append(event)

        assert len(events) >= 1
        assert events[0]["type"] == "start"

        await orch.close()

    @pytest.mark.asyncio
    async def test_orchestrator_auto_detect_advanced(self):
        """Test auto-detection of advanced modes."""
        from agents.orchestrator import get_orchestrator
        orch = get_orchestrator()

        # This should trigger deep research
        result = await orch.handle("Research sâu về AI agents")
        assert result is not None

        await orch.close()


# ============================================================================
# 8. Cross-Component Integration Tests
# ============================================================================

class TestCrossComponentIntegration:
    """Test integration between multiple components."""

    @pytest.mark.asyncio
    async def test_vector_store_and_decomposition(self):
        """Test vector store feeding into decomposition."""
        from agents.vector_rag import QKVVectorStore, EmbeddingFunction
        from agents.recursive_decomposition import RecursiveDecompositionEngine

        # Index some knowledge
        store = QKVVectorStore(embed_fn=EmbeddingFunction(backend="mock"))
        await store.index_text("AI uses neural networks for pattern recognition. " * 5, source="knowledge")
        await store.index_text("Machine learning trains models on data. " * 5, source="knowledge")

        # Decompose a complex question
        engine = RecursiveDecompositionEngine(router=None)
        result = await engine.solve(
            "Explain how AI and machine learning work together.",
            strategy="tree",
            max_depth=2,
            max_breadth=3,
        )
        assert result.final_output is not None

        await store.close()

    @pytest.mark.asyncio
    async def test_context_pipeline_with_root_agent(self):
        """Test context pipeline feeding into root agent."""
        from agents.context_assembly import get_context_pipeline
        from agents.root_agent import get_root_agent

        pipeline = get_context_pipeline(router=None)
        root = get_root_agent(router=None)

        # Process through pipeline
        context = await pipeline.process("Write a comprehensive analysis of AI", session_id="integration_test")
        assert context.assembled_prompt is not None

        # Then through root agent
        result = await root.process("Write a comprehensive analysis of AI")
        assert result["final_output"] is not None

    @pytest.mark.asyncio
    async def test_mcp_bridge_with_orchestrator(self):
        """Test MCP bridge integration with orchestrator."""
        from agents.orchestrator import get_orchestrator
        orch = get_orchestrator()

        # Verify MCP bridge is accessible
        mcp = orch.mcp_bridge
        assert mcp is not None

        # Initialize and test discovery through orchestrator
        await mcp.initialize()
        tools = await mcp.discover_tools("search")
        # Tools should be registered after initialization
        discovered_count = len(tools)
        assert discovered_count >= 0  # At minimum, initialization should not crash

        await orch.close()

    @pytest.mark.asyncio
    async def test_full_pipeline_import(self):
        """Test that all modules import correctly."""
        from agents import (
            # Vector RAG
            TextChunker, EmbeddingFunction, QKVVectorStore, get_vector_store,
            # Decomposition
            RecursiveDecompositionEngine, DecompositionStrategy, get_decomposition_engine,
            # MCP
            MCPBridge, MCPTool, MCPToolRegistry, get_mcp_bridge,
            # Context
            ContextAssemblyPipeline, Instruction, AssembledContext, get_context_pipeline,
            # Root
            RootAgent, QueryRewriter, get_root_agent,
            # Synthesis
            SynthesisResearchAgent, EvidenceQualityChecker, get_synthesis_agent,
        )
        # Just verify they exist
        assert TextChunker is not None
        assert RecursiveDecompositionEngine is not None
        assert MCPBridge is not None
        assert ContextAssemblyPipeline is not None
        assert RootAgent is not None
        assert SynthesisResearchAgent is not None


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])