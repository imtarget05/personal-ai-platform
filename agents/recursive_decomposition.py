#!/usr/bin/env python3
"""
Recursive Decomposition Engine
===============================

Phân rã đệ quy bài toán phức tạp:
  1. Parse & chunk — chia nhỏ data thành các sub-problems
  2. Analyze sub-LLM — xử lý từng chunk bằng LLM chuyên biệt
  3. Aggregate — tổng hợp kết quả từ các sub-solutions

Supports:
  - Tree decomposition (divide & conquer)
  - Sequential decomposition (step-by-step)
  - Map-reduce decomposition (parallel chunks)
  - Recursive refinement (iterative deepening)
"""

import asyncio
import json
import logging
import time
import uuid
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)


# ============================================================================
# Data Models
# ============================================================================

class DecompositionStrategy(str, Enum):
    """Strategy for decomposing a problem."""
    TREE = "tree"               # Divide & conquer tree
    SEQUENTIAL = "sequential"   # Step-by-step chain
    MAP_REDUCE = "map_reduce"   # Parallel chunks → merge
    RECURSIVE = "recursive"     # Recursive refinement


@dataclass
class SubProblem:
    """A sub-problem in the decomposition tree."""
    id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    parent_id: Optional[str] = None
    description: str = ""
    prompt: str = ""
    depth: int = 0
    order: int = 0
    dependencies: List[str] = field(default_factory=list)
    result: Optional[str] = None
    score: float = 0.0
    error: Optional[str] = None
    children: List['SubProblem'] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class DecompositionResult:
    """Result of a full decomposition."""
    id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    original_problem: str = ""
    strategy: DecompositionStrategy = DecompositionStrategy.TREE
    root: Optional[SubProblem] = None
    final_output: str = ""
    sub_results: List[Dict[str, Any]] = field(default_factory=list)
    total_sub_problems: int = 0
    max_depth: int = 0
    total_latency_sec: float = 0.0
    success: bool = False


# ============================================================================
# Problem Decomposer
# ============================================================================

class ProblemDecomposer:
    """
    Decomposes complex problems into sub-problems.
    Uses LLM to identify natural decomposition points.
    """

    def __init__(self, router=None):
        self.router = router

    async def decompose(
        self,
        problem: str,
        strategy: DecompositionStrategy = DecompositionStrategy.TREE,
        max_depth: int = 3,
        max_breadth: int = 5,
    ) -> SubProblem:
        """
        Decompose a problem into a tree of sub-problems.
        Returns the root SubProblem with children populated.
        """
        root = SubProblem(
            description=problem,
            prompt=problem,
            depth=0,
            order=0,
        )

        if strategy == DecompositionStrategy.TREE:
            await self._decompose_tree(root, max_depth, max_breadth, 0)
        elif strategy == DecompositionStrategy.SEQUENTIAL:
            await self._decompose_sequential(root, max_breadth)
        elif strategy == DecompositionStrategy.MAP_REDUCE:
            await self._decompose_map_reduce(root, max_breadth)
        elif strategy == DecompositionStrategy.RECURSIVE:
            await self._decompose_recursive(root, max_depth)

        return root

    async def _decompose_tree(
        self,
        node: SubProblem,
        max_depth: int,
        max_breadth: int,
        current_depth: int,
    ):
        """Recursive tree decomposition."""
        if current_depth >= max_depth:
            return

        sub_problems = await self._llm_decompose(node.description, max_breadth)
        if not sub_problems:
            return

        for i, sp in enumerate(sub_problems[:max_breadth]):
            child = SubProblem(
                parent_id=node.id,
                description=sp,
                prompt=sp,
                depth=current_depth + 1,
                order=i,
            )
            node.children.append(child)

            # Recurse
            await self._decompose_tree(child, max_depth, max_breadth, current_depth + 1)

    async def _decompose_sequential(
        self,
        root: SubProblem,
        max_steps: int,
    ):
        """Sequential step-by-step decomposition."""
        steps = await self._llm_decompose_sequential(root.description, max_steps)
        prev_id = root.id

        for i, step in enumerate(steps[:max_steps]):
            child = SubProblem(
                parent_id=root.id,
                description=step,
                prompt=step,
                depth=1,
                order=i,
                dependencies=[prev_id] if i > 0 else [],
            )
            root.children.append(child)
            prev_id = child.id

    async def _decompose_map_reduce(
        self,
        root: SubProblem,
        max_chunks: int,
    ):
        """Map-reduce: parallel chunks."""
        chunks = await self._llm_decompose(root.description, max_chunks)

        for i, chunk in enumerate(chunks[:max_chunks]):
            child = SubProblem(
                parent_id=root.id,
                description=chunk,
                prompt=chunk,
                depth=1,
                order=i,
            )
            root.children.append(child)

    async def _decompose_recursive(
        self,
        root: SubProblem,
        max_depth: int,
    ):
        """Recursive refinement: decompose → solve → identify gaps → refine."""
        await self._decompose_tree(root, max_depth, 3, 0)

    async def _llm_decompose(self, problem: str, max_parts: int) -> List[str]:
        """Use LLM to decompose a problem into sub-problems."""
        if not self.router:
            return self._heuristic_decompose(problem, max_parts)

        prompt = f"""Decompose the following problem into {max_parts} smaller, independent sub-problems.
Each sub-problem should be self-contained and solvable separately.

Problem: {problem}

Return ONLY a JSON array of strings, each string being a sub-problem description.
Example: ["Sub-problem 1", "Sub-problem 2", "Sub-problem 3"]
"""

        try:
            result = await self.router.generate(
                prompt=prompt,
                model="qwen2.5:7b",
                system_prompt="You are a problem decomposition expert. Return only valid JSON arrays.",
            )
            text = result.get("text", "").strip()
            # Extract JSON array
            import re
            json_match = re.search(r'\[.*?\]', text, re.DOTALL)
            if json_match:
                parts = json.loads(json_match.group())
                if isinstance(parts, list):
                    return [str(p) for p in parts if p]
        except Exception as e:
            logger.warning(f"LLM decompose failed: {e}")

        return self._heuristic_decompose(problem, max_parts)

    def _heuristic_decompose(self, problem: str, max_parts: int) -> List[str]:
        """Heuristic decomposition when LLM is unavailable."""
        sentences = [s.strip() for s in problem.replace('?', '.').replace('!', '.').split('.') if s.strip()]
        if len(sentences) >= max_parts:
            return sentences[:max_parts]

        # Split by commas or conjunctions
        import re
        clauses = re.split(r'[,;]|\band\b|\bhoặc\b|\bvà\b', problem)
        clauses = [c.strip() for c in clauses if len(c.strip()) > 20]
        if clauses:
            return clauses[:max_parts]

        # Fallback: split by character count
        chunk_size = max(len(problem) // max_parts, 50)
        parts = []
        for i in range(0, len(problem), chunk_size):
            part = problem[i:i + chunk_size].strip()
            if part:
                parts.append(part)
        return parts[:max_parts]

    async def _llm_decompose_sequential(self, problem: str, max_steps: int) -> List[str]:
        """Use LLM to create sequential steps."""
        if not self.router:
            return self._heuristic_decompose(problem, max_steps)

        prompt = f"""Break down this problem into {max_steps} sequential steps.
Each step should build on the previous one.

Problem: {problem}

Return ONLY a JSON array of strings, each being a step description.
Example: ["Step 1: ...", "Step 2: ...", "Step 3: ..."]
"""

        try:
            result = await self.router.generate(
                prompt=prompt,
                model="qwen2.5:7b",
                system_prompt="You are a planning expert. Return only valid JSON arrays.",
            )
            text = result.get("text", "").strip()
            import re
            json_match = re.search(r'\[.*?\]', text, re.DOTALL)
            if json_match:
                parts = json.loads(json_match.group())
                if isinstance(parts, list):
                    return [str(p) for p in parts if p]
        except Exception as e:
            logger.warning(f"LLM sequential decompose failed: {e}")

        return self._heuristic_decompose(problem, max_steps)


# ============================================================================
# Sub-Problem Executor
# ============================================================================

class SubProblemExecutor:
    """
    Executes sub-problems using LLM or specialized agents.
    Supports parallel execution of independent sub-problems.
    """

    def __init__(self, router=None, agent_registry=None):
        self.router = router
        self.agent_registry = agent_registry

    async def execute(
        self,
        sub_problem: SubProblem,
        context: Optional[Dict[str, Any]] = None,
    ) -> SubProblem:
        """Execute a single sub-problem."""
        context = context or {}
        start = time.time()

        try:
            if self.router:
                # Build context from parent results
                parent_context = ""
                if sub_problem.parent_id and context.get("results"):
                    parent_context = context["results"].get(sub_problem.parent_id, "")

                prompt = sub_problem.prompt
                if parent_context:
                    prompt = f"Context from previous step:\n{parent_context}\n\nTask: {sub_problem.prompt}"

                result = await self.router.generate(
                    prompt=prompt,
                    model="qwen2.5:7b",
                    system_prompt="You are solving a sub-problem. Be thorough and precise.",
                )
                sub_problem.result = result.get("text", "")
                sub_problem.score = 0.8  # Default score
            else:
                # Mock execution
                sub_problem.result = f"[SOLVED] {sub_problem.description[:100]}..."
                sub_problem.score = 0.8

        except Exception as e:
            logger.error(f"Sub-problem {sub_problem.id} failed: {e}")
            sub_problem.error = str(e)
            sub_problem.score = 0.0

        return sub_problem

    async def execute_all(
        self,
        root: SubProblem,
        strategy: DecompositionStrategy = DecompositionStrategy.TREE,
    ) -> SubProblem:
        """Execute all sub-problems in the decomposition tree."""
        if strategy == DecompositionStrategy.MAP_REDUCE:
            await self._execute_parallel(root.children)
        elif strategy == DecompositionStrategy.SEQUENTIAL:
            await self._execute_sequential(root.children)
        else:
            await self._execute_tree(root)

        return root

    async def _execute_tree(self, node: SubProblem):
        """Execute tree: children first, then aggregate."""
        if not node.children:
            await self.execute(node)
            return

        # Execute children in parallel (they're independent at same depth)
        all_leaves = self._get_leaves(node)
        await self._execute_parallel(all_leaves)

        # Then execute parent with children's results as context
        children_summary = "\n\n".join([
            f"--- Sub-problem {c.order}: {c.description} ---\n{c.result or ''}"
            for c in node.children if c.result
        ])
        if children_summary:
            context = {"results": {c.id: c.result or "" for c in node.children if c.result}}
            node.prompt = f"{node.description}\n\nSub-results:\n{children_summary}\n\nSynthesize these results."
            await self.execute(node, context)

    async def _execute_sequential(self, nodes: List[SubProblem]):
        """Execute sequentially (each depends on previous)."""
        context = {"results": {}}
        for node in nodes:
            if node.dependencies:
                # Gather dependency results
                dep_results = []
                for dep_id in node.dependencies:
                    if dep_id in context["results"]:
                        dep_results.append(context["results"][dep_id])
                if dep_results:
                    node.prompt = f"Previous results:\n{' '.join(dep_results)}\n\n{node.prompt}"

            await self.execute(node, context)
            context["results"][node.id] = node.result or ""

    async def _execute_parallel(self, nodes: List[SubProblem]):
        """Execute independent nodes in parallel."""
        tasks = [self.execute(node) for node in nodes]
        await asyncio.gather(*tasks, return_exceptions=True)

    def _get_leaves(self, node: SubProblem) -> List[SubProblem]:
        """Get all leaf nodes (no children)."""
        leaves = []
        if not node.children:
            leaves.append(node)
        else:
            for child in node.children:
                leaves.extend(self._get_leaves(child))
        return leaves


# ============================================================================
# Result Aggregator
# ============================================================================

class DecompositionAggregator:
    """
    Aggregates results from sub-problems into final output.
    Supports multiple aggregation strategies.
    """

    def __init__(self, router=None):
        self.router = router

    async def aggregate(
        self,
        root: SubProblem,
        strategy: DecompositionStrategy = DecompositionStrategy.TREE,
    ) -> str:
        """Aggregate all sub-results into final output."""
        if strategy == DecompositionStrategy.MAP_REDUCE:
            return await self._aggregate_map_reduce(root)
        elif strategy == DecompositionStrategy.SEQUENTIAL:
            return self._aggregate_sequential(root)
        elif strategy == DecompositionStrategy.RECURSIVE:
            return await self._aggregate_recursive(root)
        else:
            return await self._aggregate_tree(root)

    async def _aggregate_tree(self, root: SubProblem) -> str:
        """Aggregate tree: use root's result if available, else synthesize."""
        if root.result and root.score >= 0.7:
            return root.result

        # Synthesize from children
        if root.children:
            children_text = "\n\n".join([
                f"## {c.description}\n{c.result or 'No result'}"
                for c in root.children if c.result
            ])
            if self.router:
                prompt = f"""Synthesize the following sub-results into a coherent final answer.

Original Problem: {root.description}

Sub-Results:
{children_text}

Provide a comprehensive, well-structured final answer."""
                try:
                    result = await self.router.generate(
                        prompt=prompt,
                        model="qwen2.5:7b",
                        system_prompt="You are a synthesis expert. Combine sub-results into a coherent whole.",
                    )
                    return result.get("text", children_text)
                except Exception:
                    pass
            return children_text

        return root.result or ""

    async def _aggregate_map_reduce(self, root: SubProblem) -> str:
        """Map-reduce: merge all parallel results."""
        results = [c.result for c in root.children if c.result]
        if not results:
            return ""

        if len(results) == 1:
            return results[0]

        if self.router:
            combined = "\n\n---\n\n".join([f"Part {i+1}:\n{r}" for i, r in enumerate(results)])
            prompt = f"""Merge the following parts into a single coherent document.
Remove duplicates, ensure logical flow, maintain all key information.

{combined}

Provide the merged result."""
            try:
                result = await self.router.generate(
                    prompt=prompt,
                    model="qwen2.5:7b",
                    system_prompt="You are a document merger. Combine parts seamlessly.",
                )
                return result.get("text", combined)
            except Exception:
                pass

        return "\n\n".join(results)

    def _aggregate_sequential(self, root: SubProblem) -> str:
        """Sequential: concatenate in order."""
        parts = []
        for child in sorted(root.children, key=lambda c: c.order):
            if child.result:
                parts.append(child.result)
        return "\n\n".join(parts)

    async def _aggregate_recursive(self, root: SubProblem) -> str:
        """Recursive: refine iteratively."""
        return await self._aggregate_tree(root)


# ============================================================================
# Main Decomposition Engine
# ============================================================================

class RecursiveDecompositionEngine:
    """
    Main engine that orchestrates the full decomposition pipeline:
    Decompose → Execute → Aggregate
    """

    def __init__(self, router=None, agent_registry=None):
        self.decomposer = ProblemDecomposer(router)
        self.executor = SubProblemExecutor(router, agent_registry)
        self.aggregator = DecompositionAggregator(router)

    async def solve(
        self,
        problem: str,
        strategy: DecompositionStrategy = DecompositionStrategy.TREE,
        max_depth: int = 3,
        max_breadth: int = 5,
    ) -> DecompositionResult:
        """
        Solve a complex problem using recursive decomposition.

        Args:
            problem: The complex problem to solve
            strategy: Decomposition strategy
            max_depth: Maximum recursion depth
            max_breadth: Maximum children per node

        Returns:
            DecompositionResult with final_output and sub-results
        """
        start = time.time()
        result = DecompositionResult(
            original_problem=problem,
            strategy=strategy,
        )

        strategy_name = strategy.value if hasattr(strategy, 'value') else str(strategy)
        logger.info(f"[Decomposition] Solving: {problem[:100]}... (strategy={strategy_name})")

        # Step 1: Decompose
        root = await self.decomposer.decompose(problem, strategy, max_depth, max_breadth)
        result.root = root

        # Count total sub-problems and max depth
        def count_nodes(node: SubProblem, depth: int = 0) -> Tuple[int, int]:
            n = 1
            md = depth
            for child in node.children:
                cn, cmd = count_nodes(child, depth + 1)
                n += cn
                md = max(md, cmd)
            return n, md

        total, max_d = count_nodes(root)
        result.total_sub_problems = total
        result.max_depth = max_d

        # Step 2: Execute
        root = await self.executor.execute_all(root, strategy)

        # Step 3: Aggregate
        final_output = await self.aggregator.aggregate(root, strategy)
        result.final_output = final_output

        # Build sub-results
        def collect_results(node: SubProblem) -> List[Dict[str, Any]]:
            items = [{
                "id": node.id,
                "description": node.description[:100],
                "depth": node.depth,
                "order": node.order,
                "has_result": node.result is not None,
                "score": node.score,
                "error": node.error,
            }]
            for child in node.children:
                items.extend(collect_results(child))
            return items

        result.sub_results = collect_results(root)
        result.total_latency_sec = round(time.time() - start, 2)
        result.success = root.score >= 0.5 or bool(final_output)

        logger.info(
            f"[Decomposition] Done in {result.total_latency_sec}s, "
            f"{result.total_sub_problems} sub-problems, success={result.success}"
        )

        return result


# ============================================================================
# Convenience API
# ============================================================================

_default_engine: Optional[RecursiveDecompositionEngine] = None


def get_decomposition_engine(router=None) -> RecursiveDecompositionEngine:
    """Get singleton decomposition engine."""
    global _default_engine
    if _default_engine is None:
        _default_engine = RecursiveDecompositionEngine(router=router)
    return _default_engine