#!/usr/bin/env python3
"""
Root Agent — Multi-Agent Coordinator
=====================================

Root agent pattern:
  User → Root Agent → Coordinator → Final Output
             ├── Planner (chọn tìm đường)
             ├── Query Rewriter (viết lại câu hỏi)
             └── RAG Agent (tìm nhiều nguồn)

Flow:
  1. Receive user query
  2. Rewrite query for optimal retrieval
  3. Plan search/execution strategy
  4. Coordinate sub-agents for parallel work
  5. Aggregate results
  6. Iterative improvement loop
"""

import asyncio
import json
import logging
import time
import uuid
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)


# ============================================================================
# Data Models
# ============================================================================

@dataclass
class RewrittenQuery:
    """A rewritten version of the original query."""
    original: str = ""
    rewritten: str = ""
    strategy: str = "direct"  # direct, expanded, decomposed, alternative
    focus_areas: List[str] = field(default_factory=list)
    reasoning: str = ""


@dataclass
class SearchPlan:
    """Plan for searching and retrieving information."""
    queries: List[RewrittenQuery] = field(default_factory=list)
    sources: List[str] = field(default_factory=list)
    depth: int = 1  # 1=quick, 2=detailed, 3=exhaustive
    max_results_per_query: int = 5


@dataclass
class EvidenceItem:
    """A piece of evidence found during research."""
    id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    content: str = ""
    source: str = ""
    relevance_score: float = 0.0
    query_used: str = ""
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class SubAgentTask:
    """A task for a sub-agent to execute."""
    id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    agent_name: str = ""
    prompt: str = ""
    context: Dict[str, Any] = field(default_factory=dict)
    result: Optional[str] = None
    status: str = "pending"
    error: Optional[str] = None


# ============================================================================
# Query Rewriter
# ============================================================================

class QueryRewriter:
    """
    Viết lại câu hỏi để tối ưu retrieval.
    Strategies: direct, expanded, decomposed, alternative.
    """

    def __init__(self, router=None):
        self.router = router

    async def rewrite(self, query: str, strategy: str = "auto") -> List[RewrittenQuery]:
        """Rewrite the query using the specified strategy."""
        if strategy == "auto":
            return await self._auto_rewrite(query)
        elif strategy == "expanded":
            return [await self._expand_query(query)]
        elif strategy == "decomposed":
            return await self._decompose_query(query)
        elif strategy == "alternative":
            return [await self._alternative_query(query)]
        else:
            return [RewrittenQuery(original=query, rewritten=query, strategy="direct")]

    async def _auto_rewrite(self, query: str) -> List[RewrittenQuery]:
        """Automatically choose and apply the best rewrite strategy."""
        if self.router:
            prompt = f"""Rewrite the following query for optimal information retrieval.
Generate 3 versions:
1. Expanded: Add related terms and context
2. Decomposed: Break into sub-questions
3. Alternative: Rephrase from different angle

Original Query: {query}

Return ONLY a JSON object with:
- expanded: string
- decomposed: array of 2-3 strings
- alternative: string
- reasoning: string

Example: {{"expanded": "...", "decomposed": ["...", "..."], "alternative": "...", "reasoning": "..."}}
"""
            try:
                result = await self.router.generate(
                    prompt=prompt,
                    model="qwen2.5:7b",
                    system_prompt="You are a query optimization expert. Return only valid JSON.",
                )
                text = result.get("text", "").strip()
                import re
                json_match = re.search(r'\{.*\}', text, re.DOTALL)
                if json_match:
                    data = json.loads(json_match.group())
                    rewritten = []

                    expanded = data.get("expanded", "")
                    if expanded and expanded != query:
                        rewritten.append(RewrittenQuery(
                            original=query, rewritten=expanded,
                            strategy="expanded", reasoning=data.get("reasoning", ""),
                        ))

                    for sub_q in data.get("decomposed", []):
                        if sub_q:
                            rewritten.append(RewrittenQuery(
                                original=query, rewritten=sub_q,
                                strategy="decomposed",
                            ))

                    alt = data.get("alternative", "")
                    if alt and alt != query:
                        rewritten.append(RewrittenQuery(
                            original=query, rewritten=alt,
                            strategy="alternative",
                        ))

                    if rewritten:
                        return rewritten
            except Exception as e:
                logger.warning(f"Auto rewrite failed: {e}")

        # Fallback: simple rewrites
        return [
            RewrittenQuery(original=query, rewritten=query, strategy="direct"),
            RewrittenQuery(original=query, rewritten=f"{query} detailed analysis", strategy="expanded"),
        ]

    async def _expand_query(self, query: str) -> RewrittenQuery:
        """Expand query with related terms."""
        if self.router:
            prompt = f"""Expand this query for better search results. Add related terms, synonyms, and context.

Query: {query}

Return ONLY the expanded query string, nothing else."""
            try:
                result = await self.router.generate(
                    prompt=prompt,
                    model="qwen2.5:7b",
                    system_prompt="You expand search queries. Return only the expanded query.",
                )
                expanded = result.get("text", "").strip()
                if expanded and expanded != query:
                    return RewrittenQuery(original=query, rewritten=expanded, strategy="expanded")
            except Exception:
                pass

        return RewrittenQuery(original=query, rewritten=query, strategy="direct")

    async def _decompose_query(self, query: str) -> List[RewrittenQuery]:
        """Decompose query into sub-questions."""
        if self.router:
            prompt = f"""Break this query into 2-3 specific sub-questions for thorough research.

Query: {query}

Return ONLY a JSON array of strings.
Example: ["What is X?", "How does X work?", "What are the benefits of X?"]"""
            try:
                result = await self.router.generate(
                    prompt=prompt,
                    model="qwen2.5:7b",
                    system_prompt="You decompose queries. Return only valid JSON arrays.",
                )
                text = result.get("text", "").strip()
                import re
                json_match = re.search(r'\[.*?\]', text, re.DOTALL)
                if json_match:
                    sub_queries = json.loads(json_match.group())
                    return [
                        RewrittenQuery(original=query, rewritten=sq, strategy="decomposed")
                        for sq in sub_queries if sq
                    ]
            except Exception:
                pass

        return [RewrittenQuery(original=query, rewritten=query, strategy="direct")]

    async def _alternative_query(self, query: str) -> RewrittenQuery:
        """Create an alternative phrasing."""
        if self.router:
            prompt = f"""Rephrase this query from a different perspective to find diverse results.

Query: {query}

Return ONLY the rephrased query, nothing else."""
            try:
                result = await self.router.generate(
                    prompt=prompt,
                    model="qwen2.5:7b",
                    system_prompt="You rephrase queries. Return only the rephrased query.",
                )
                alt = result.get("text", "").strip()
                if alt and alt != query:
                    return RewrittenQuery(original=query, rewritten=alt, strategy="alternative")
            except Exception:
                pass

        return RewrittenQuery(original=query, rewritten=query, strategy="direct")


# ============================================================================
# Search Planner — chọn tìm đường
# ============================================================================

class SearchPlanner:
    """
    Planner: chọn tìm đường — determines the search strategy.
    """

    def __init__(self, router=None):
        self.router = router

    async def plan(self, query: str, rewritten_queries: List[RewrittenQuery]) -> SearchPlan:
        """Create a search plan based on the query."""
        plan = SearchPlan(queries=rewritten_queries)

        # Determine search depth
        if self.router:
            prompt = f"""Determine the search depth needed for this query.

Query: {query}

Return ONLY a number:
1 = quick (simple fact, definition)
2 = detailed (explanation, comparison)
3 = exhaustive (research, analysis, report)

Example: 2"""
            try:
                result = await self.router.generate(
                    prompt=prompt,
                    model="qwen2.5:7b",
                    system_prompt="You determine search depth. Return only a number 1-3.",
                )
                text = result.get("text", "").strip()
                try:
                    depth = int(text)
                    plan.depth = max(1, min(3, depth))
                except ValueError:
                    pass
            except Exception:
                pass

        # Set max results based on depth
        plan.max_results_per_query = plan.depth * 3

        # Determine sources
        query_lower = query.lower()
        if any(w in query_lower for w in ["news", "recent", "latest", "current", "today"]):
            plan.sources = ["web", "news"]
        elif any(w in query_lower for w in ["code", "api", "library", "function"]):
            plan.sources = ["docs", "github", "web"]
        elif any(w in query_lower for w in ["research", "paper", "study", "analysis"]):
            plan.sources = ["academic", "web"]
        else:
            plan.sources = ["web"]

        return plan

    async def select_path(self, query: str, available_paths: List[str]) -> str:
        """
        Chọn tìm đường — select the best search/execution path.
        """
        if not available_paths:
            return "direct"

        if self.router:
            prompt = f"""Select the best approach for this query.

Query: {query}
Available approaches: {', '.join(available_paths)}

Return ONLY the name of the best approach."""
            try:
                result = await self.router.generate(
                    prompt=prompt,
                    model="qwen2.5:7b",
                    system_prompt="You select the best approach. Return only the approach name.",
                )
                selected = result.get("text", "").strip()
                if selected in available_paths:
                    return selected
            except Exception:
                pass

        return available_paths[0]


# ============================================================================
# RAG Agent — tìm nhiều nguồn
# ============================================================================

class RAGRetrievalAgent:
    """
    RAG Agent: tìm nhiều nguồn — retrieves from multiple sources.
    """

    def __init__(self, vector_store=None, mcp_bridge=None):
        self.vector_store = vector_store
        self.mcp_bridge = mcp_bridge

    async def retrieve(self, query: str, top_k: int = 5) -> List[EvidenceItem]:
        """Retrieve evidence from multiple sources."""
        evidence = []

        # Source 1: Vector store (knowledge base)
        if self.vector_store:
            try:
                results = await self.vector_store.hybrid_query(query, top_k=top_k)
                for r in results:
                    evidence.append(EvidenceItem(
                        content=r.text,
                        source=f"knowledge_base (score={r.score})",
                        relevance_score=r.score,
                        query_used=query,
                    ))
            except Exception as e:
                logger.warning(f"Vector store query failed: {e}")

        # Source 2: MCP web search
        if self.mcp_bridge:
            try:
                result = await self.mcp_bridge.process(query, auto_execute=True)
                for exec_ in result.get("executions", []):
                    if exec_.get("status") == "completed" and exec_.get("result"):
                        results_data = exec_["result"].get("results", [])
                        for r_data in results_data:
                            evidence.append(EvidenceItem(
                                content=r_data.get("snippet", ""),
                                source=r_data.get("url", "web_search"),
                                relevance_score=0.7,
                                query_used=query,
                            ))
            except Exception as e:
                logger.warning(f"MCP search failed: {e}")

        # Source 3: LLM-generated context
        evidence.append(EvidenceItem(
            content=f"LLM knowledge about: {query}",
            source="llm_knowledge",
            relevance_score=0.5,
            query_used=query,
        ))

        # Deduplicate and sort by relevance
        seen = set()
        unique_evidence = []
        for item in evidence:
            content_hash = item.content[:100]
            if content_hash not in seen:
                seen.add(content_hash)
                unique_evidence.append(item)

        unique_evidence.sort(key=lambda x: x.relevance_score, reverse=True)
        return unique_evidence[:top_k]


# ============================================================================
# Sub-Agent Coordinator
# ============================================================================

class SubAgentCoordinator:
    """
    Agent coordinator: manages specialized worker agents.
    Multi-agent collaboration with parallel execution.
    """

    def __init__(self, agent_registry=None):
        self.agent_registry = agent_registry

    async def coordinate(self, tasks: List[SubAgentTask]) -> List[SubAgentTask]:
        """Execute multiple sub-agent tasks in parallel."""
        async def run_task(task: SubAgentTask):
            task.status = "running"
            try:
                if self.agent_registry:
                    agent = self.agent_registry.get(task.agent_name)
                    result = await agent.run(task.prompt, context=task.context)
                    task.result = result.get("output", "")
                    task.status = "completed"
                else:
                    # Mock execution
                    task.result = f"[{task.agent_name}] Processed: {task.prompt[:100]}..."
                    task.status = "completed"
            except Exception as e:
                task.error = str(e)
                task.status = "failed"
            return task

        # Run independent tasks in parallel
        tasks_without_deps = [t for t in tasks if t.status == "pending"]
        if tasks_without_deps:
            results = await asyncio.gather(
                *[run_task(t) for t in tasks_without_deps],
                return_exceptions=True,
            )
            for i, result in enumerate(results):
                if isinstance(result, Exception):
                    tasks_without_deps[i].status = "failed"
                    tasks_without_deps[i].error = str(result)

        return tasks

    async def run_agent(self, agent_name: str, prompt: str, context: Optional[Dict] = None) -> str:
        """Run a single agent and get result."""
        task = SubAgentTask(agent_name=agent_name, prompt=prompt, context=context or {})
        result = await self.coordinate([task])
        return result[0].result or ""


# ============================================================================
# Iterative Improvement Loop
# ============================================================================

class IterativeImprover:
    """
    Iterative improvement loop for autonomous task execution.
    Keeps refining until quality threshold is met or max iterations reached.
    """

    def __init__(self, router=None, max_iterations: int = 3, quality_threshold: float = 0.7):
        self.router = router
        self.max_iterations = max_iterations
        self.quality_threshold = quality_threshold

    async def improve(
        self,
        draft: str,
        original_query: str,
        evidence: List[EvidenceItem],
    ) -> Tuple[str, int, float]:
        """
        Iteratively improve the output.
        Returns: (final_output, iterations_used, final_score)
        """
        current = draft
        best_output = draft
        best_score = self._heuristic_score(draft)

        for iteration in range(self.max_iterations):
            score = self._heuristic_score(current)
            if score >= self.quality_threshold:
                return current, iteration + 1, score

            if self.router:
                # Ask for improvement
                evidence_text = "\n".join([
                    f"[Source: {e.source}] {e.content[:300]}"
                    for e in evidence[:3]
                ])

                prompt = f"""Improve the following output based on the criteria below.

Original Query: {original_query}

Current Output:
{current[:1000]}

Evidence Available:
{evidence_text}

Issues to fix:
- Quality score: {score:.2f} (need >= {self.quality_threshold})
- Ensure completeness, accuracy, and clarity

Provide an improved version. Return ONLY the improved output."""
                try:
                    result = await self.router.generate(
                        prompt=prompt,
                        model="qwen2.5:7b",
                        system_prompt="You improve content quality. Return only the improved content.",
                    )
                    improved = result.get("text", "").strip()
                    if improved and improved != current:
                        current = improved
                        new_score = self._heuristic_score(improved)
                        if new_score > best_score:
                            best_output = improved
                            best_score = new_score
                except Exception as e:
                    logger.warning(f"Improvement iteration {iteration} failed: {e}")

        return best_output, self.max_iterations, best_score

    def _heuristic_score(self, text: str) -> float:
        """Simple heuristic quality score."""
        if not text:
            return 0.0
        words = len(text.split())
        score = min(1.0, words / 500) * 0.4  # Length: up to 0.4

        # Structure bonus
        if "\n## " in text or "\n# " in text:
            score += 0.2
        if "\n- " in text or "\n* " in text:
            score += 0.1

        # Substance
        if "\n" in text and len(text) > 200:
            score += 0.2

        return min(1.0, score)


# ============================================================================
# Root Agent — Main Entry Point
# ============================================================================

class RootAgent:
    """
    Root Agent — the top-level coordinator for the entire agent system.
    
    Flow: User → Root Agent → Coordinator → Final Output
    
    Components:
    - Planner: chọn tìm đường (search/execution strategy)
    - Query Rewriter: viết lại câu hỏi (query optimization)
    - RAG Agent: tìm nhiều nguồn (multi-source retrieval)
    - Coordinator: agent coordinator (sub-agent management)
    - Iterative Improver: quality improvement loop
    """

    def __init__(
        self,
        router=None,
        agent_registry=None,
        vector_store=None,
        mcp_bridge=None,
    ):
        self.router = router
        self.agent_registry = agent_registry
        self.vector_store = vector_store
        self.mcp_bridge = mcp_bridge

        # Sub-components
        self.query_rewriter = QueryRewriter(router)
        self.search_planner = SearchPlanner(router)
        self.rag_agent = RAGRetrievalAgent(vector_store, mcp_bridge)
        self.coordinator = SubAgentCoordinator(agent_registry)
        self.improver = IterativeImprover(router)

    async def process(
        self,
        query: str,
        context: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Process a user query end-to-end.
        
        Flow:
        1. Query Rewriting — optimize query for retrieval
        2. Planning — determine search/execution strategy
        3. RAG Retrieval — gather evidence from multiple sources
        4. Sub-Agent Coordination — delegate to specialized agents
        5. Synthesis — combine results into final output
        6. Iterative Improvement — refine until quality threshold
        """
        start = time.time()
        context = context or {}
        result = {
            "query": query,
            "timestamp": time.time(),
            "steps": [],
        }

        logger.info(f"[RootAgent] Processing: {query[:100]}")

        # Step 1: Rewrite queries
        rewritten = await self.query_rewriter.rewrite(query)
        result["steps"].append({
            "step": "query_rewriting",
            "queries": [r.rewritten for r in rewritten],
        })
        logger.info(f"[RootAgent] Rewritten {len(rewritten)} queries")

        # Step 2: Plan search strategy
        plan = await self.search_planner.plan(query, rewritten)
        result["steps"].append({
            "step": "planning",
            "depth": plan.depth,
            "sources": plan.sources,
        })
        logger.info(f"[RootAgent] Plan: depth={plan.depth}, sources={plan.sources}")

        # Step 3: Retrieve evidence from all rewritten queries
        all_evidence: List[EvidenceItem] = []
        retrieval_tasks = []
        for rq in rewritten:
            retrieval_tasks.append(self.rag_agent.retrieve(rq.rewritten, top_k=plan.max_results_per_query))
        
        retrieval_results = await asyncio.gather(*retrieval_tasks, return_exceptions=True)
        for res in retrieval_results:
            if isinstance(res, list):
                all_evidence.extend(res)

        # Deduplicate and sort
        seen_texts = set()
        unique_evidence = []
        for item in sorted(all_evidence, key=lambda x: x.relevance_score, reverse=True):
            if item.content[:100] not in seen_texts:
                seen_texts.add(item.content[:100])
                unique_evidence.append(item)

        result["steps"].append({
            "step": "retrieval",
            "evidence_count": len(unique_evidence),
            "sources": list(set(e.source.split("(")[0].strip() for e in unique_evidence)),
        })
        logger.info(f"[RootAgent] Retrieved {len(unique_evidence)} evidence items")

        # Step 4: Initial synthesis via sub-agents
        synthesis_tasks = []

        # Research agent
        evidence_context = "\n\n".join([
            f"--- Source: {e.source} ---\n{e.content[:500]}"
            for e in unique_evidence[:5]
        ])

        synthesis_tasks.append(SubAgentTask(
            agent_name="research_agent",
            prompt=f"Research query: {query}\n\nEvidence:\n{evidence_context}\n\nProvide comprehensive findings.",
        ))

        if plan.depth >= 2:
            synthesis_tasks.append(SubAgentTask(
                agent_name="summary_agent",
                prompt=f"Summarize the key findings about: {query}",
            ))

        executed_tasks = await self.coordinator.coordinate(synthesis_tasks)

        # Build synthesis from sub-agent results
        synthesis_parts = []
        for task in executed_tasks:
            if task.result:
                synthesis_parts.append(task.result)

        initial_output = "\n\n".join(synthesis_parts) if synthesis_parts else ""

        # If no agents executed, generate via LLM
        if not initial_output and self.router:
            try:
                rag_context = "\n\n".join([
                    f"[{i+1}] {e.content[:500]}"
                    for i, e in enumerate(unique_evidence[:5])
                ])
                gen_result = await self.router.generate(
                    prompt=f"""Synthesize the following information into a comprehensive response.

Query: {query}

Evidence:
{rag_context}

Provide a well-structured response with citations to evidence sources.""",
                    model="qwen2.5:7b",
                    system_prompt="You synthesize information from multiple sources into coherent responses.",
                )
                initial_output = gen_result.get("text", "")
            except Exception as e:
                logger.error(f"Generation failed: {e}")

        result["steps"].append({
            "step": "synthesis",
            "has_output": bool(initial_output),
        })

        # Step 5: Iterative improvement
        if initial_output:
            final_output, iterations, score = await self.improver.improve(
                initial_output, query, unique_evidence
            )
            result["final_output"] = final_output
            result["quality_score"] = score
            result["improvement_iterations"] = iterations
        else:
            result["final_output"] = "Unable to generate output for this query."
            result["quality_score"] = 0.0
            result["improvement_iterations"] = 0

        result["total_latency_sec"] = round(time.time() - start, 2)
        result["success"] = result["quality_score"] >= 0.5

        logger.info(
            f"[RootAgent] Done in {result['total_latency_sec']}s, "
            f"score={result['quality_score']:.2f}, success={result['success']}"
        )

        return result

    async def close(self):
        """Clean up resources."""
        pass


# ============================================================================
# Convenience API
# ============================================================================

_default_root_agent: Optional[RootAgent] = None


def get_root_agent(
    router=None,
    agent_registry=None,
    vector_store=None,
    mcp_bridge=None,
) -> RootAgent:
    """Get singleton root agent instance."""
    global _default_root_agent
    if _default_root_agent is None:
        _default_root_agent = RootAgent(
            router=router,
            agent_registry=agent_registry,
            vector_store=vector_store,
            mcp_bridge=mcp_bridge,
        )
    return _default_root_agent