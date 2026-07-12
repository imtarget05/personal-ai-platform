# Autonomous Agent System — Full Architecture

## Overview

The Autonomous Agent System implements a complete multi-agent AI architecture with recursive decomposition, vector RAG with Q/K/V embeddings, MCP tool integration, context assembly pipeline, and autonomous research capabilities.

## Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────────┐
│                        User / CLI / API                              │
└───────────────────────────┬─────────────────────────────────────────┘
                            │
┌───────────────────────────▼─────────────────────────────────────────┐
│                      Orchestrator (Entry Point)                      │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐  ┌─────────┐ │
│  │Intent        │→ │Task          │→ │Parallel      │→ │Result   │ │
│  │Classifier    │  │Planner       │  │Executor      │  │Aggregator│ │
│  └──────────────┘  └──────────────┘  └──────────────┘  └─────────┘ │
│                                                                     │
│  ┌──────────────────────────────────────────────────────────────┐   │
│  │              Advanced Pipelines (auto-detected)               │   │
│  │  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌───────────────┐   │   │
│  │  │Root Agent│ │Research  │ │Decompose │ │MCP Bridge     │   │   │
│  │  │(full     │ │(evidence │ │(recursive│ │(tool discovery│   │   │
│  │  │pipeline) │ │+ citation)│ │solving)  │ │+ execution)   │   │   │
│  │  └──────────┘ └──────────┘ └──────────┘ └───────────────┘   │   │
│  └──────────────────────────────────────────────────────────────┘   │
└───────────────────────────┬─────────────────────────────────────────┘
                            │
┌───────────────────────────▼─────────────────────────────────────────┐
│                      Core Components                                 │
│                                                                     │
│  ┌──────────────────────┐  ┌──────────────────────────────────┐    │
│  │  Vector RAG (Q/K/V)  │  │  Recursive Decomposition Engine  │    │
│  │  ┌────┐ ┌────┐ ┌───┐ │  │  ┌─────────┐ ┌────────┐ ┌─────┐ │    │
│  │  │ Q  │ │ K  │ │ V │ │  │  │Decompose│→│Execute │→│Aggr. │ │    │
│  │  │query│ │key │ │val│ │  │  │(parse & │ │(sub-LLM│ │(total│ │    │
│  │  │     │ │type│ │info│ │  │  │ chunk)  │ │process)│ │result│ │    │
│  │  └────┘ └────┘ └───┘ │  │  └─────────┘ └────────┘ └─────┘ │    │
│  └──────────────────────┘  └──────────────────────────────────┘    │
│                                                                     │
│  ┌──────────────────────┐  ┌──────────────────────────────────┐    │
│  │  Context Assembly    │  │  MCP Bridge                      │    │
│  │  ┌─────────┐ ┌─────┐ │  │  ┌──────────┐ ┌───────┐ ┌────┐ │    │
│  │  │Instruct │→│Mem  │ │  │  │Discover  │→│Select │→│Exec│ │    │
│  │  │(parse)  │ │(retr)│ │  │  │(tools)   │ │(AI    │ │(run│ │    │
│  │  └─────────┘ └─────┘ │  │  │          │ │choose)│ │tool)│ │    │
│  │  ┌─────────┐ ┌─────┐ │  │  └──────────┘ └───────┘ └────┘ │    │
│  │  │Skills   │→│Plan │ │  └──────────────────────────────────┘    │
│  │  │(match)  │ │(steps)│ │                                        │
│  │  └─────────┘ └─────┘ │  ┌──────────────────────────────────┐    │
│  │  ┌─────────┐ ┌─────┐ │  │  Synthesis Research Agent        │    │
│  │  │Guardrails│→│Eval │ │  │  evidence→draft→missing→rewrite │    │
│  │  │(safety) │ │(score)│ │  │  → gather more → finalize      │    │
│  │  └─────────┘ └─────┘ │  │  → citations                    │    │
│  └──────────────────────┘  └──────────────────────────────────┘    │
│                                                                     │
│  ┌──────────────────────────────────────────────────────────────┐   │
│  │  Root Agent (Multi-Agent Coordinator)                        │   │
│  │  ┌──────────────┐ ┌──────────────┐ ┌──────────────────┐     │   │
│  │  │QueryRewriter │→│SearchPlanner │→│RAGRetrievalAgent │     │   │
│  │  │(viết lại câu │  │(chọn tìm     │  │(tìm nhiều nguồn) │     │   │
│  │  │ hỏi)         │  │ đường)       │  │                  │     │   │
│  │  └──────────────┘ └──────────────┘ └──────────────────┘     │   │
│  │  ┌──────────────────┐ ┌────────────────────────────┐        │   │
│  │  │SubAgentCoordinator│→│IterativeImprover (quality │        │   │
│  │  │(multi-agent)      │  │ loop until threshold)    │        │   │
│  │  └──────────────────┘ └────────────────────────────┘        │   │
│  └──────────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────────┘
                            │
┌───────────────────────────▼─────────────────────────────────────────┐
│                    22+ Specialized Agents                            │
│  ┌────────┐ ┌────────┐ ┌────────┐ ┌────────┐ ┌────────┐ ┌────────┐ │
│  │Writer  │ │Research│ │Code    │ │DevOps  │ │Social  │ │Image   │ │
│  │Agent   │ │Agent   │ │Agent   │ │Agent   │ │Agent   │ │Agent   │ │
│  └────────┘ └────────┘ └────────┘ └────────┘ └────────┘ └────────┘ │
│  ┌────────┐ ┌────────┐ ┌────────┐ ┌────────┐ ┌────────┐ ┌────────┐ │
│  │SEO     │ │Summary │ │Outline │ │Data    │ │Report  │ │RAG     │ │
│  │Agent   │ │Agent   │ │Agent   │ │Agent   │ │Agent   │ │Agent   │ │
│  └────────┘ └────────┘ └────────┘ └────────┘ └────────┘ └────────┘ │
│  ┌────────┐ ┌────────┐ ┌────────┐ ┌────────┐ ┌────────┐ ┌────────┐ │
│  │Chat    │ │Email   │ │Workflow│ │Code Rev│ │Test    │ │Monitor │ │
│  │Agent   │ │Agent   │ │Agent   │ │Agent   │ │Agent   │ │Agent   │ │
│  └────────┘ └────────┘ └────────┘ └────────┘ └────────┘ └────────┘ │
└─────────────────────────────────────────────────────────────────────┘
```

## Component Details

### 1. Vector RAG — Q/K/V Embedding System (`agents/vector_rag.py`)

Implements the Q/K/V vector retrieval pattern:
- **Token → embedding vector → sinh 3 vectors:**
  - **Query (Q):** đang tìm thông tin gì (what is being searched)
  - **Key (K):** chứa loại thông tin gì (what type of info it contains)
  - **Value (V):** thông tin thật sự (the actual information)
- Q-K attention scoring for retrieval
- Dense + sparse hybrid search (BM25)
- Recursive chunking with overlapping windows

**Key Classes:**
- `TextChunker` — Splits text into overlapping chunks (paragraph, sentence, token, recursive)
- `EmbeddingFunction` — Converts text → embedding vector (mock, Ollama, OpenAI)
- `QKVVectorStore` — Stores and retrieves QKV vectors with hybrid search

### 2. Recursive Decomposition Engine (`agents/recursive_decomposition.py`)

Phân rã đệ quy bài toán phức tạp:
1. **Parse & chunk** — chia nhỏ data thành các sub-problems
2. **Analyze sub-LLM** — xử lý từng chunk bằng LLM chuyên biệt
3. **Aggregate** — tổng hợp kết quả từ các sub-solutions

**Strategies:**
- `TREE` — Divide & conquer tree decomposition
- `SEQUENTIAL` — Step-by-step chain
- `MAP_REDUCE` — Parallel chunks → merge
- `RECURSIVE` — Recursive refinement

**Key Classes:**
- `ProblemDecomposer` — Decomposes problems using LLM or heuristics
- `SubProblemExecutor` — Executes sub-problems in parallel/sequential
- `DecompositionAggregator` — Aggregates results (tree, map-reduce, sequential)
- `RecursiveDecompositionEngine` — Main engine: Decompose → Execute → Aggregate

### 3. MCP Bridge (`agents/mcp_bridge.py`)

Implements the MCP pattern:
- **AI hỏi khả năng → MCP trả tool → AI chọn tool → server thực thi → trả kết quả**

**Key Classes:**
- `MCPToolRegistry` — Registry of all available tools across servers
- `MCPTool` / `MCPServer` — Tool and server definitions
- `LocalToolExecutor` — Executes tools locally with timeout
- `AIToolSelector` — AI-powered tool selection
- `MCPBridge` — Main bridge orchestrating the full flow

**Built-in Servers:**
- `search` — Web search and URL fetching
- `knowledge` — Knowledge base and memory operations
- `content` — Image generation and sentiment analysis
- `system` — Command execution and health checks

### 4. Context Assembly Pipeline (`agents/context_assembly.py`)

Thiết lập: instruction → memory → context assembly
Tư duy và lập plan: skill & planner
Hành động và an toàn: tools, guardrails, subagents
Đánh giá: evaluations

**Pipeline:**
1. **Instruction** — Parse user intent and extract structured instructions
2. **Memory** — Retrieve relevant history and knowledge
3. **Context Assembly** — Combine instruction + memory + RAG into full context
4. **Skill Integration** — Match skills to tasks
5. **Planning** — Create execution plan
6. **Guardrails** — Safety checks
7. **Execution** — Run with tools/subagents
8. **Evaluation** — Score and improve

**Key Classes:**
- `InstructionParser` — Parse raw text into structured instructions
- `MemoryRetriever` — Retrieve relevant memory from conversation history
- `ContextAssembler` — Assemble full context into a single prompt
- `SkillManager` — Manage and match skills to tasks
- `Planner` — Create step-by-step execution plans
- `SafetyGuardrails` — Input/output safety checks
- `Evaluator` — Evaluate output quality
- `ContextAssemblyPipeline` — Full pipeline orchestrator

### 5. Root Agent (`agents/root_agent.py`)

Root agent pattern:
```
User → Root Agent → Coordinator → Final Output
           ├── Planner (chọn tìm đường)
           ├── Query Rewriter (viết lại câu hỏi)
           └── RAG Agent (tìm nhiều nguồn)
```

**Flow:**
1. **Query Rewriting** — Optimize query for retrieval (direct, expanded, decomposed, alternative)
2. **Planning** — Determine search/execution strategy and depth
3. **RAG Retrieval** — Gather evidence from multiple sources (vector store, MCP, LLM)
4. **Sub-Agent Coordination** — Delegate to specialized agents in parallel
5. **Synthesis** — Combine results into final output
6. **Iterative Improvement** — Refine until quality threshold is met

**Key Classes:**
- `QueryRewriter` — Viết lại câu hỏi để tối ưu retrieval
- `SearchPlanner` — Chọn tìm đường (search/execution strategy)
- `RAGRetrievalAgent` — Tìm nhiều nguồn (multi-source retrieval)
- `SubAgentCoordinator` — Agent coordinator (sub-agent management)
- `IterativeImprover` — Quality improvement loop
- `RootAgent` — Top-level coordinator

### 6. Synthesis Research Agent (`agents/synthesis_agent.py`)

Chỉ tổng hợp sau cùng khi đã đủ sufficient context (đủ bằng chứng).
Research Agent: tự động tìm kiếm tổng hợp dữ liệu và xuất báo cáo có trích dẫn nguồn.

**Pipeline:**
1. **Evidence Gathering** — Collect from multiple sources
2. **Quality Check** — Verify sufficient context
3. **Gap Analysis** — Identify missing information
4. **Draft Building** — Create structured report
5. **Iterative Refinement** — Fill gaps with targeted searches
6. **Citation** — Add proper source attribution

**Key Classes:**
- `EvidenceQualityChecker` — Check if sufficient evidence exists
- `DraftBuilder` — Build and refine structured drafts
- `CitationFormatter` — Format citations with source attribution
- `SynthesisResearchAgent` — Full research pipeline

### 7. Orchestrator Integration (`agents/orchestrator.py`)

The Orchestrator is the single entry point that integrates all components:

**Standard Pipeline:**
- Intent Classification → Task Planning → Parallel Execution → Aggregation

**Advanced Pipelines (auto-detected or mode-specified):**
- `Root Agent` — Full multi-agent coordination
- `Deep Research` — Auto-search, evidence gathering, report with citations
- `Decomposition` — Complex problem breakdown
- `MCP Bridge` — Tool discovery and execution
- `Synthesis` — Multi-source synthesis with gap analysis

**Auto-detection triggers:**
- "research sâu", "deep research", "xuất báo cáo" → Deep Research
- "decompose", "phân rã", "complex problem" → Decomposition
- Long requests (>200 words) → Decomposition

## Usage Examples

### Basic Usage
```python
from agents.orchestrator import get_orchestrator

orch = get_orchestrator()
result = await orch.handle("Write a blog about AI agents")
print(result.final_output)
```

### Advanced Research
```python
result = await orch.handle_advanced(
    "Research the latest AI trends in 2025",
    mode="research"
)
print(result.final_output)
```

### Complex Problem Decomposition
```python
result = await orch.handle_advanced(
    "How to build a scalable microservices architecture?",
    mode="decompose"
)
print(result.final_output)
```

### MCP Tool Discovery
```python
result = await orch.handle_advanced(
    "Search the web for AI news",
    mode="mcp"
)
print(result.final_output)
```

### Direct Component Usage
```python
# Vector RAG
from agents.vector_rag import get_vector_store
store = get_vector_store()
await store.index_text("AI knowledge content", source="docs")
results = await store.hybrid_query("What is AI?")

# Recursive Decomposition
from agents.recursive_decomposition import get_decomposition_engine
engine = get_decomposition_engine()
result = await engine.solve("Complex problem here")

# Context Assembly
from agents.context_assembly import get_context_pipeline
pipeline = get_context_pipeline()
context = await pipeline.process("User request")

# Root Agent
from agents.root_agent import get_root_agent
agent = get_root_agent()
result = await agent.process("Research query")

# Synthesis Research
from agents.synthesis_agent import get_synthesis_agent
agent = get_synthesis_agent()
report = await agent.research("Research topic")
```

## File Structure

```
agents/
├── __init__.py                    # Package exports
├── base.py                        # BaseAgent class
├── all_agents.py                  # 22+ specialized agents
├── orchestrator.py                # Central orchestrator (entry point)
├── vector_rag.py                  # Q/K/V embedding system
├── recursive_decomposition.py     # Recursive decomposition engine
├── mcp_bridge.py                  # MCP tool bridge
├── context_assembly.py            # Context assembly pipeline
├── root_agent.py                  # Root agent coordinator
├── synthesis_agent.py             # Synthesis & research agent
├── research_agent.py              # Research agent (wrapper)
├── image_agent.py                 # Image generation agent
├── slack_approval_agent.py        # Slack approval agent
├── adk_agent.py                   # ADK agent
├── autonomous_engine.py           # Autonomous engine
├── context_manager.py             # Context manager
├── gateway.py                     # API gateway
├── guardrails.py                  # Guardrails
├── lifecycle.py                   # Lifecycle management
├── monitoring.py                  # Monitoring
├── task_scheduler.py              # Task scheduler
└── tests/
    └── test_new_components.py     # 60 comprehensive tests
```

## Test Coverage

- **60 new tests** covering all components
- **16 existing tests** still passing
- **100% pass rate** across all 76 tests

Test categories:
1. Vector RAG (7 tests) — Chunking, embedding, QKV indexing, hybrid query
2. Recursive Decomposition (6 tests) — All strategies, execution, aggregation
3. MCP Bridge (10 tests) — Registry, discovery, execution, history
4. Context Assembly (10 tests) — Parsing, memory, assembly, skills, guardrails, evaluation
5. Root Agent (9 tests) — Query rewriting, planning, retrieval, coordination, improvement
6. Synthesis Agent (7 tests) — Evidence quality, draft building, citations, research
7. Orchestrator Integration (8 tests) — All modes, streaming, auto-detection
8. Cross-Component Integration (4 tests) — Combined workflows