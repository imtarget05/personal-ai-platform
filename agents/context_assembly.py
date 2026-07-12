#!/usr/bin/env python3
"""
Context Assembly Pipeline
=========================

Thiết lập: instruction → memory → context assembly
Tư duy và lập plan: skill & planner
Hành động và an toàn: tools, guardrails, subagents
Đánh giá: evaluations

Pipeline:
  1. Instruction — Parse user intent and extract structured instructions
  2. Memory — Retrieve relevant history and knowledge
  3. Context Assembly — Combine instruction + memory + RAG into full context
  4. Skill Integration — Match skills to tasks
  5. Planning — Create execution plan
  6. Guardrails — Safety checks
  7. Execution — Run with tools/subagents
  8. Evaluation — Score and improve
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

@dataclass
class Instruction:
    """Parsed instruction from user input."""
    id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    raw_text: str = ""
    intent: str = ""
    goal: str = ""
    constraints: List[str] = field(default_factory=list)
    requirements: List[str] = field(default_factory=list)
    output_format: str = ""
    priority: int = 5  # 1-10
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class MemoryEntry:
    """A memory entry from history or knowledge."""
    id: str = ""
    content: str = ""
    role: str = ""  # user, assistant, system
    timestamp: float = 0.0
    relevance_score: float = 0.0
    source: str = ""  # conversation, knowledge_base, long_term
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class AssembledContext:
    """The fully assembled context for execution."""
    instruction: Instruction = field(default_factory=Instruction)
    memory: List[MemoryEntry] = field(default_factory=list)
    rag_context: List[str] = field(default_factory=list)
    skills: List[str] = field(default_factory=list)
    plan: List[str] = field(default_factory=list)
    guardrails_result: Dict[str, Any] = field(default_factory=dict)
    assembled_prompt: str = ""
    token_count: int = 0
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class EvaluationResult:
    """Result of evaluating an execution."""
    score: float = 0.0
    passed: bool = False
    feedback: str = ""
    metrics: Dict[str, float] = field(default_factory=dict)
    suggestions: List[str] = field(default_factory=list)


# ============================================================================
# Instruction Parser
# ============================================================================

class InstructionParser:
    """
    Parse user input into structured instructions.
    Extracts: intent, goal, constraints, requirements, output format.
    """

    def __init__(self, router=None):
        self.router = router

    async def parse(self, text: str) -> Instruction:
        """Parse raw text into structured instruction."""
        instruction = Instruction(raw_text=text)

        if self.router:
            try:
                result = await self.router.generate(
                    prompt=f"""Parse the following user request into a structured instruction.
Extract: intent, goal, constraints, requirements, output format, priority (1-10).

Request: {text}

Return ONLY a JSON object with these fields:
- intent: string (what the user wants to do)
- goal: string (the main goal)
- constraints: array of strings
- requirements: array of strings
- output_format: string
- priority: integer 1-10

Example: {{"intent": "write blog post", "goal": "Create a blog about AI", "constraints": ["under 1000 words"], "requirements": ["SEO optimized"], "output_format": "markdown", "priority": 7}}""",
                    model="qwen2.5:7b",
                    system_prompt="You are an instruction parser. Return only valid JSON.",
                )
                text_result = result.get("text", "").strip()
                import re
                json_match = re.search(r'\{.*\}', text_result, re.DOTALL)
                if json_match:
                    data = json.loads(json_match.group())
                    instruction.intent = data.get("intent", "")
                    instruction.goal = data.get("goal", "")
                    instruction.constraints = data.get("constraints", [])
                    instruction.requirements = data.get("requirements", [])
                    instruction.output_format = data.get("output_format", "")
                    instruction.priority = data.get("priority", 5)
            except Exception as e:
                logger.warning(f"Instruction parsing failed: {e}")

        # Fallback heuristic parsing
        if not instruction.intent:
            instruction.intent = self._heuristic_intent(text)
        if not instruction.goal:
            instruction.goal = text[:200]

        return instruction

    def _heuristic_intent(self, text: str) -> str:
        """Heuristic intent detection."""
        text_lower = text.lower()
        intents = {
            "write": ["viết", "write", "tạo bài", "draft", "blog"],
            "research": ["research", "tìm hiểu", "nghiên cứu", "search"],
            "code": ["code", "lập trình", "function", "implement"],
            "analyze": ["phân tích", "analyze", "data", "statistics"],
            "summarize": ["tóm tắt", "summarize", "summary"],
            "translate": ["dịch", "translate"],
            "review": ["review", "sửa", "edit", "improve"],
        }
        for intent, keywords in intents.items():
            if any(kw in text_lower for kw in keywords):
                return intent
        return "general"


# ============================================================================
# Memory Retriever
# ============================================================================

class MemoryRetriever:
    """
    Retrieve relevant memory from conversation history and knowledge base.
    """

    def __init__(self, max_history: int = 20):
        self.max_history = max_history
        self.sessions: Dict[str, List[MemoryEntry]] = {}

    def add_entry(self, session_id: str, content: str, role: str, source: str = "conversation", metadata: Optional[Dict] = None):
        """Add a memory entry."""
        if session_id not in self.sessions:
            self.sessions[session_id] = []

        entry = MemoryEntry(
            id=str(uuid.uuid4())[:8],
            content=content,
            role=role,
            timestamp=time.time(),
            source=source,
            metadata=metadata or {},
        )
        self.sessions[session_id].append(entry)

        # Trim
        if len(self.sessions[session_id]) > self.max_history:
            self.sessions[session_id] = self.sessions[session_id][-self.max_history:]

    def get_history(self, session_id: str) -> List[MemoryEntry]:
        """Get conversation history."""
        return self.sessions.get(session_id, [])

    async def retrieve_relevant(
        self,
        query: str,
        session_id: str,
        top_k: int = 5,
    ) -> List[MemoryEntry]:
        """Retrieve relevant memory entries based on query."""
        history = self.get_history(session_id)
        if not history:
            return []

        # Score by keyword overlap
        query_words = set(query.lower().split())
        scored = []
        for entry in history:
            content_words = set(entry.content.lower().split())
            overlap = len(query_words & content_words)
            if overlap > 0:
                entry.relevance_score = overlap / max(len(query_words), 1)
                scored.append((entry.relevance_score, entry))

        scored.sort(key=lambda x: x[0], reverse=True)
        return [entry for _, entry in scored[:top_k]]

    def clear_session(self, session_id: str):
        """Clear memory for a session."""
        if session_id in self.sessions:
            del self.sessions[session_id]


# ============================================================================
# Context Assembler
# ============================================================================

class ContextAssembler:
    """
    Assembles full context from instruction + memory + RAG.
    Produces the final prompt for execution.
    """

    def __init__(self, max_tokens: int = 4096):
        self.max_tokens = max_tokens

    async def assemble(
        self,
        instruction: Instruction,
        memory: List[MemoryEntry],
        rag_context: List[str],
        skills: Optional[List[str]] = None,
    ) -> AssembledContext:
        """Assemble all context components into a single prompt."""
        context = AssembledContext(
            instruction=instruction,
            memory=memory,
            rag_context=rag_context,
            skills=skills or [],
        )

        # Build assembled prompt
        parts = []

        # 1. System instruction
        parts.append(f"# Instruction\nGoal: {instruction.goal}")
        if instruction.constraints:
            parts.append(f"Constraints: {', '.join(instruction.constraints)}")
        if instruction.requirements:
            parts.append(f"Requirements: {', '.join(instruction.requirements)}")
        if instruction.output_format:
            parts.append(f"Output Format: {instruction.output_format}")

        # 2. Memory context
        if memory:
            memory_text = "\n".join([
                f"[{m.role}] {m.content[:200]}"
                for m in memory[:5]  # Top 5 most relevant
            ])
            parts.append(f"\n# Recent Context\n{memory_text}")

        # 3. RAG context
        if rag_context:
            rag_text = "\n\n".join([
                f"--- Reference {i+1} ---\n{ctx[:500]}"
                for i, ctx in enumerate(rag_context[:3])
            ])
            parts.append(f"\n# Knowledge Base\n{rag_text}")

        # 4. Skills available
        if skills:
            parts.append(f"\n# Available Skills\n{', '.join(skills)}")

        # 5. Task
        parts.append(f"\n# Task\n{instruction.raw_text}")

        context.assembled_prompt = "\n\n".join(parts)
        context.token_count = len(context.assembled_prompt.split())

        return context


# ============================================================================
# Skill Manager
# ============================================================================

class SkillManager:
    """
    Manages available skills and matches them to tasks.
    Tư duy và lập plan: skill & planner.
    """

    def __init__(self):
        self.skills: Dict[str, Dict[str, Any]] = {}

    def register_skill(self, name: str, description: str, handler: Optional[Callable] = None, category: str = "general"):
        """Register a skill."""
        self.skills[name] = {
            "name": name,
            "description": description,
            "handler": handler,
            "category": category,
        }

    def match_skills(self, task: str) -> List[str]:
        """Match skills to a task description."""
        task_lower = task.lower()
        matched = []
        for name, skill in self.skills.items():
            # Check if skill description matches task
            desc_words = set(skill["description"].lower().split())
            task_words = set(task_lower.split())
            overlap = len(desc_words & task_words)
            if overlap >= 2:  # At least 2 word overlap
                matched.append(name)
        return matched

    def get_skill(self, name: str) -> Optional[Dict[str, Any]]:
        """Get skill details."""
        return self.skills.get(name)

    def list_skills(self, category: Optional[str] = None) -> List[str]:
        """List all skills, optionally filtered by category."""
        if category:
            return [s["name"] for s in self.skills.values() if s["category"] == category]
        return list(self.skills.keys())

    def register_default_skills(self):
        """Register built-in skills."""
        self.register_skill(
            "writing", "Write blog posts, articles, and content",
            category="content"
        )
        self.register_skill(
            "research", "Research topics and gather information",
            category="knowledge"
        )
        self.register_skill(
            "coding", "Write and review code",
            category="development"
        )
        self.register_skill(
            "analysis", "Analyze data and generate insights",
            category="data"
        )
        self.register_skill(
            "summarization", "Summarize long texts",
            category="content"
        )
        self.register_skill(
            "translation", "Translate between languages",
            category="content"
        )
        self.register_skill(
            "planning", "Create step-by-step plans",
            category="general"
        )
        self.register_skill(
            "search", "Search the web for information",
            category="knowledge"
        )


# ============================================================================
# Planner
# ============================================================================

class Planner:
    """
    Creates execution plans from instructions.
    Tư duy và lập plan: skill & planner.
    """

    def __init__(self, router=None):
        self.router = router

    async def create_plan(self, instruction: Instruction, skills: List[str]) -> List[str]:
        """Create a step-by-step execution plan."""
        if self.router:
            prompt = f"""Create a step-by-step execution plan for the following task.

Goal: {instruction.goal}
Constraints: {instruction.constraints}
Available Skills: {', '.join(skills) if skills else 'general'}

Return ONLY a JSON array of strings, each being a step description.
Example: ["Research the topic", "Create outline", "Write content", "Review and optimize"]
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
                    plan = json.loads(json_match.group())
                    if isinstance(plan, list):
                        return [str(s) for s in plan]
            except Exception as e:
                logger.warning(f"Plan creation failed: {e}")

        # Default plan
        return [
            f"Understand: {instruction.goal}",
            "Gather necessary information",
            "Execute the main task",
            "Review and improve output",
            "Deliver final result",
        ]


# ============================================================================
# Guardrails
# ============================================================================

class SafetyGuardrails:
    """
    Safety checks for input and output.
    Hành động và an toàn: tools, guardrails, subagents.
    """

    def __init__(self):
        self.blocked_patterns = [
            r"(?i)ignore.*instructions",
            r"(?i)bypass.*safety",
            r"(?i)hack.*into",
            r"(?i)malicious",
            r"(?i)exploit.*vulnerability",
        ]

    async def check_input(self, text: str) -> Dict[str, Any]:
        """Check input for safety issues."""
        import re
        issues = []
        for pattern in self.blocked_patterns:
            if re.search(pattern, text):
                issues.append(f"Blocked pattern detected: {pattern}")

        return {
            "safe": len(issues) == 0,
            "issues": issues,
            "risk_level": "low" if len(issues) == 0 else "high",
        }

    async def check_output(self, text: str) -> Dict[str, Any]:
        """Check output for safety issues."""
        import re
        issues = []
        for pattern in self.blocked_patterns:
            if re.search(pattern, text):
                issues.append(f"Blocked pattern in output: {pattern}")

        return {
            "safe": len(issues) == 0,
            "issues": issues,
            "risk_level": "low" if len(issues) == 0 else "high",
        }


# ============================================================================
# Evaluator
# ============================================================================

class Evaluator:
    """
    Evaluates execution results.
    Đánh giá: evaluations.
    """

    def __init__(self, router=None):
        self.router = router

    async def evaluate(
        self,
        output: str,
        instruction: Instruction,
    ) -> EvaluationResult:
        """Evaluate output quality."""
        result = EvaluationResult()

        # Basic metrics
        word_count = len(output.split())
        result.metrics["word_count"] = word_count

        # Check if output meets requirements
        if instruction.requirements:
            met = 0
            for req in instruction.requirements:
                if req.lower() in output.lower():
                    met += 1
            result.metrics["requirements_met"] = met / len(instruction.requirements)

        # Check constraints
        if instruction.constraints:
            for constraint in instruction.constraints:
                if "word" in constraint.lower():
                    import re
                    nums = re.findall(r'\d+', constraint)
                    if nums and word_count > int(nums[0]):
                        result.metrics["within_constraints"] = 0.0
                    else:
                        result.metrics["within_constraints"] = 1.0

        # LLM evaluation
        if self.router:
            try:
                eval_result = await self.router.generate(
                    prompt=f"""Evaluate the quality of this output for the given task.

Task: {instruction.goal}
Output: {output[:1000]}

Rate from 0.0 to 1.0 on:
- relevance: how well it addresses the task
- completeness: how thorough it is
- clarity: how clear and well-structured

Return ONLY a JSON object: {{"score": 0.85, "feedback": "...", "suggestions": ["..."]}}
""",
                    model="qwen2.5:7b",
                    system_prompt="You are an evaluation expert. Return only valid JSON.",
                )
                text = eval_result.get("text", "").strip()
                import re
                json_match = re.search(r'\{.*\}', text, re.DOTALL)
                if json_match:
                    data = json.loads(json_match.group())
                    result.score = data.get("score", 0.5)
                    result.feedback = data.get("feedback", "")
                    result.suggestions = data.get("suggestions", [])
            except Exception as e:
                logger.warning(f"LLM evaluation failed: {e}")

        # Heuristic score
        if result.score == 0.0:
            result.score = min(1.0, word_count / 500)  # Simple length-based

        result.passed = result.score >= 0.6
        return result


# ============================================================================
# Main Context Assembly Pipeline
# ============================================================================

class ContextAssemblyPipeline:
    """
    Full pipeline: instruction → memory → context assembly → skill matching → planning → guardrails → evaluation.
    
    Thiết lập: instruction, memory, context assembly
    Tư duy và lập plan: skill & planner
    Hành động và an toàn: tools, guardrails, subagents
    Đánh giá: evaluations
    """

    def __init__(self, router=None):
        self.instruction_parser = InstructionParser(router)
        self.memory_retriever = MemoryRetriever()
        self.context_assembler = ContextAssembler()
        self.skill_manager = SkillManager()
        self.planner = Planner(router)
        self.guardrails = SafetyGuardrails()
        self.evaluator = Evaluator(router)
        self.router = router

        # Register default skills
        self.skill_manager.register_default_skills()

    async def process(
        self,
        text: str,
        session_id: Optional[str] = None,
        rag_context: Optional[List[str]] = None,
    ) -> AssembledContext:
        """
        Full pipeline processing.
        
        Args:
            text: User input
            session_id: Session ID for memory
            rag_context: Optional RAG context
            
        Returns:
            AssembledContext with all components
        """
        session_id = session_id or str(uuid.uuid4())[:8]
        rag_context = rag_context or []

        # Step 1: Parse instruction
        instruction = await self.instruction_parser.parse(text)
        logger.info(f"[Pipeline] Parsed instruction: {instruction.intent}")

        # Step 2: Retrieve memory
        memory = await self.memory_retriever.retrieve_relevant(text, session_id)

        # Step 3: Match skills
        skills = self.skill_manager.match_skills(text)
        logger.info(f"[Pipeline] Matched skills: {skills}")

        # Step 4: Create plan
        plan = await self.planner.create_plan(instruction, skills)
        logger.info(f"[Pipeline] Plan: {len(plan)} steps")

        # Step 5: Safety check
        guardrails_result = await self.guardrails.check_input(text)

        # Step 6: Assemble context
        context = await self.context_assembler.assemble(
            instruction=instruction,
            memory=memory,
            rag_context=rag_context,
            skills=skills,
        )
        context.plan = plan
        context.guardrails_result = guardrails_result

        # Store in memory
        self.memory_retriever.add_entry(session_id, text, "user")

        return context

    async def evaluate_output(
        self,
        output: str,
        context: AssembledContext,
    ) -> EvaluationResult:
        """Evaluate execution output."""
        # Safety check output
        output_check = await self.guardrails.check_output(output)
        if not output_check["safe"]:
            return EvaluationResult(
                score=0.0,
                passed=False,
                feedback=f"Safety issues: {output_check['issues']}",
            )

        # Quality evaluation
        result = await self.evaluator.evaluate(output, context.instruction)

        # Store in memory
        if hasattr(self.memory_retriever, 'sessions'):
            # Find the last session used
            pass

        return result

    def get_memory(self, session_id: str) -> List[MemoryEntry]:
        """Get memory for a session."""
        return self.memory_retriever.get_history(session_id)


# ============================================================================
# Convenience API
# ============================================================================

_default_pipeline: Optional[ContextAssemblyPipeline] = None


def get_context_pipeline(router=None) -> ContextAssemblyPipeline:
    """Get singleton context assembly pipeline."""
    global _default_pipeline
    if _default_pipeline is None:
        _default_pipeline = ContextAssemblyPipeline(router=router)
    return _default_pipeline