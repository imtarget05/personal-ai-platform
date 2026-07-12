#!/usr/bin/env python3
"""
Synthesis Agent — Sufficient Context Validation & Report Generation
===================================================================

Chỉ tổng hợp sau cùng khi đã đủ sufficient context (đủ bằng chứng).
Pipeline:
  evidence → draft → missing → rewrite query → gather more → finalize

Research Agent: tự động tìm kiếm tổng hợp dữ liệu và xuất báo cáo có trích dẫn nguồn.
"""

import asyncio
import json
import logging
import time
import uuid
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)


# ============================================================================
# Data Models
# ============================================================================

@dataclass
class EvidenceChunk:
    """A piece of evidence with source tracking."""
    id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    content: str = ""
    source: str = ""
    source_url: str = ""
    relevance: float = 0.0
    date: str = ""
    topics: List[str] = field(default_factory=list)


@dataclass
class SynthesisDraft:
    """A draft of the synthesis report."""
    sections: Dict[str, str] = field(default_factory=dict)
    evidence_used: List[str] = field(default_factory=list)
    missing_topics: List[str] = field(default_factory=list)
    citations: List[Dict[str, str]] = field(default_factory=list)


@dataclass
class GapAnalysis:
    """Analysis of what's missing from the evidence."""
    topics_covered: List[str] = field(default_factory=list)
    topics_missing: List[str] = field(default_factory=list)
    confidence: float = 0.0  # 0-1 how confident in the output
    suggested_queries: List[str] = field(default_factory=list)
    reasoning: str = ""


# ============================================================================
# Evidence Quality Checker
# ============================================================================

class EvidenceQualityChecker:
    """
    Checks if we have sufficient evidence for synthesis.
    Only synthesized when sufficient context is available.
    """

    def __init__(self, min_evidence_count: int = 2, min_confidence: float = 0.5):
        self.min_evidence_count = min_evidence_count
        self.min_confidence = min_confidence

    def has_sufficient_evidence(self, evidence: List[EvidenceChunk]) -> Tuple[bool, float, str]:
        """
        Check if we have enough evidence to synthesize.
        Returns: (sufficient, confidence, reasoning)
        """
        if not evidence:
            return False, 0.0, "No evidence available"

        # Count high-relevance evidence
        high_relevance = [e for e in evidence if e.relevance >= 0.6]
        medium_relevance = [e for e in evidence if e.relevance >= 0.3 and e.relevance < 0.6]

        # Check coverage of sources
        sources = set(e.source for e in evidence)

        # Calculate confidence based on evidence quality
        confidence = 0.0
        reasons = []

        if len(high_relevance) >= self.min_evidence_count:
            confidence += 0.4
            reasons.append(f"{len(high_relevance)} high-relevance items")
        elif len(medium_relevance) >= self.min_evidence_count:
            confidence += 0.2
            reasons.append(f"{len(medium_relevance)} medium-relevance items")

        if len(sources) >= 2:
            confidence += 0.3
            reasons.append(f"Multiple sources ({len(sources)})")
        elif len(sources) >= 1:
            confidence += 0.1

        # Content length check
        total_chars = sum(len(e.content) for e in evidence)
        if total_chars >= 500:
            confidence += 0.2
            reasons.append("Substantial content")
        elif total_chars >= 200:
            confidence += 0.1

        sufficient = confidence >= self.min_confidence
        status = "sufficient" if sufficient else "insufficient"
        reasoning = f"Confidence {confidence:.2f}: {'; '.join(reasons)}" if reasons else "Low confidence"

        return sufficient, confidence, f"{status} - {reasoning}"

    def find_gaps(self, query: str, evidence: List[EvidenceChunk], router=None) -> GapAnalysis:
        """Identify topics missing from the evidence."""
        gap = GapAnalysis()
        
        # Topics that are typically needed for a comprehensive answer
        typical_topics = ["definition", "overview", "key_features", "benefits", 
                         "drawbacks", "examples", "use_cases", "comparison"]
        
        query_lower = query.lower()
        content_combined = " ".join(e.content.lower() for e in evidence)
        
        for topic in typical_topics:
            if topic in query_lower:
                gap.topics_covered.append(topic)
                if topic.replace("_", " ") in content_combined:
                    gap.topics_covered.append(topic)
                else:
                    gap.topics_missing.append(topic)
        
        # Generate suggested queries for missing topics
        for topic in gap.topics_missing:
            gap.suggested_queries.append(f"{query} {topic.replace('_', ' ')}")
        
        # Calculate confidence
        total_asked = len(gap.topics_covered) + len(gap.topics_missing)
        if total_asked > 0:
            gap.confidence = len(gap.topics_covered) / total_asked
        else:
            gap.confidence = 0.5
            
        gap.reasoning = f"Covered {len(gap.topics_covered)}/{total_asked} topics"
        return gap


# ============================================================================
# Draft Builder
# ============================================================================

class DraftBuilder:
    """
    Builds a structured draft from evidence.
    Pipeline: evidence → draft → identify missing → rewrite query → refine.
    """

    def __init__(self, router=None):
        self.router = router

    async def build_draft(
        self,
        query: str,
        evidence: List[EvidenceChunk],
    ) -> SynthesisDraft:
        """Build initial draft from evidence."""
        draft = SynthesisDraft()

        # Group evidence by topic relevance
        if self.router:
            prompt = f"""Create a structured draft report from the following evidence.

Query: {query}

Evidence:
{chr(10).join([f"[{e.source}] {e.content[:400]}" for e in evidence[:8]])}

Create sections for: overview, key findings, detailed analysis, conclusions.
For each section, provide:
1. Section title
2. Key points as bullet points
3. Which evidence sources support each point

Return ONLY a JSON object with:
- sections: {{"section_title": "content"}}
- evidence_used: array of source strings
- missing_topics: array of topics that need more info

Example: {{"sections": {{"Overview": "Key points..."}}, "evidence_used": ["src1"], "missing_topics": ["topic1"]}}"""
            try:
                result = await self.router.generate(
                    prompt=prompt,
                    model="qwen2.5:7b",
                    system_prompt="You create structured drafts. Return only valid JSON.",
                )
                text = result.get("text", "").strip()
                import re
                json_match = re.search(r'\{.*\}', text, re.DOTALL)
                if json_match:
                    data = json.loads(json_match.group())
                    draft.sections = data.get("sections", {})
                    draft.evidence_used = data.get("evidence_used", [])
                    draft.missing_topics = data.get("missing_topics", [])
                    return draft
            except Exception as e:
                logger.warning(f"Draft building failed: {e}")

        # Fallback: simple draft
        draft.sections["Summary"] = "\n".join([
            f"- {e.content[:200]}" for e in evidence[:3]
        ])
        return draft

    async def refine_draft(
        self,
        draft: SynthesisDraft,
        new_evidence: List[EvidenceChunk],
    ) -> SynthesisDraft:
        """Refine draft with new evidence."""
        if not new_evidence:
            return draft

        if self.router:
            evidence_text = "\n".join([
                f"[{e.source}] {e.content[:400]}"
                for e in new_evidence
            ])
            current_text = "\n".join([
                f"## {title}\n{content}"
                for title, content in draft.sections.items()
            ])

            prompt = f"""Refine this draft with new evidence.

Current Draft:
{current_text[:1500]}

New Evidence:
{evidence_text}

Update sections to incorporate new evidence.
Return ONLY a JSON object with sections and any remaining missing topics.

Example: {{"sections": {{"title": "content"}}, "missing_topics": []}}"""
            try:
                result = await self.router.generate(
                    prompt=prompt,
                    model="qwen2.5:7b",
                    system_prompt="You refine drafts with new evidence. Return only valid JSON.",
                )
                text = result.get("text", "").strip()
                import re
                json_match = re.search(r'\{.*\}', text, re.DOTALL)
                if json_match:
                    data = json.loads(json_match.group())
                    draft.sections.update(data.get("sections", {}))
                    draft.missing_topics = data.get("missing_topics", [])
                    draft.evidence_used.extend(
                        f"{e.source} ({e.source_url})" for e in new_evidence
                    )
            except Exception as e:
                logger.warning(f"Draft refinement failed: {e}")

        return draft


# ============================================================================
# Citation Formatter
# ============================================================================

class CitationFormatter:
    """
    Formats citations with proper source attribution.
    Xuất báo cáo có trích dẫn nguồn.
    """

    def format_citations(self, evidence: List[EvidenceChunk]) -> List[Dict[str, str]]:
        """Format evidence items as citations."""
        citations = []
        seen_sources = set()

        for i, item in enumerate(evidence, 1):
            source_key = item.source[:50]
            if source_key not in seen_sources:
                seen_sources.add(source_key)
                citations.append({
                    "id": f"[{i}]",
                    "source": item.source,
                    "url": item.source_url,
                    "relevance": f"{item.relevance:.0%}",
                    "content_preview": item.content[:150],
                })

        return citations

    def add_citations_to_text(self, text: str, citations: List[Dict[str, str]]) -> str:
        """Add citation markers to text."""
        # Simple approach: append citations section
        citation_lines = ["\n\n---\n### References\n"]
        for c in citations:
            url_part = f" - {c['url']}" if c['url'] else ""
            citation_lines.append(f"{c['id']} {c['source']}{url_part}")

        return text + "\n".join(citation_lines)


# ============================================================================
# Research Agent — Auto-search & Reporting
# ============================================================================

# Copy of the relevant agents from all_agents to avoid circular imports
# The SynthesisResearchAgent extends the pattern from the architecture


class SynthesisResearchAgent:
    """
    Research Agent: tự động tìm kiếm tổng hợp dữ liệu và xuất báo cáo có trích dẫn nguồn.
    
    Pipeline:
      1. Evidence Gathering — collect from multiple sources
      2. Quality Check — verify sufficient context
      3. Gap Analysis — identify missing information
      4. Draft Building — create structured report
      5. Iterative Refinement — fill gaps with targeted searches
      6. Citation — add proper source attribution
    """

    def __init__(self, router=None, vector_store=None, mcp_bridge=None, internet_search=None):
        self.router = router
        self.vector_store = vector_store
        self.mcp_bridge = mcp_bridge
        self.internet_search = internet_search
        self.quality_checker = EvidenceQualityChecker()
        self.draft_builder = DraftBuilder(router)
        self.citation_formatter = CitationFormatter()

    async def research(
        self,
        query: str,
        max_iterations: int = 3,
        max_evidence: int = 10,
    ) -> Dict[str, Any]:
        """
        Full research pipeline: auto-search, synthesize, report with citations.
        
        Args:
            query: Research query
            max_iterations: Max refinement iterations
            max_evidence: Max evidence items to collect
            
        Returns:
            Dict with report, citations, confidence, and process steps
        """
        start = time.time()
        result = {
            "query": query,
            "report": "",
            "citations": [],
            "confidence": 0.0,
            "iterations": 0,
            "evidence_count": 0,
            "steps": [],
        }

        logger.info(f"[ResearchAgent] Starting research: {query[:100]}")

        # Step 1: Gather initial evidence
        all_evidence = await self._gather_evidence(query, max_evidence)
        result["evidence_count"] = len(all_evidence)
        result["steps"].append({
            "step": "gather",
            "count": len(all_evidence),
        })

        # Convert to EvidenceChunk format
        evidence_chunks = [
            EvidenceChunk(
                content=e.get("content", e.get("text", "")),
                source=e.get("source", "unknown"),
                source_url=e.get("url", e.get("source_url", "")),
                relevance=e.get("relevance_score", e.get("score", 0.5)),
            )
            for e in all_evidence
        ]

        # Step 2: Check if we have sufficient evidence
        sufficient, confidence, reason = self.quality_checker.has_sufficient_evidence(evidence_chunks)
        result["confidence"] = confidence
        logger.info(f"[ResearchAgent] Evidence check: {reason}")

        # Step 3: Build draft (even if not sufficient, we'll refine)
        draft = await self.draft_builder.build_draft(query, evidence_chunks)
        result["steps"].append({
            "step": "draft",
            "sections": len(draft.sections),
            "missing_topics": draft.missing_topics,
        })

        # Step 4: Iterative refinement — fill gaps
        for iteration in range(max_iterations):
            if not draft.missing_topics or sufficient:
                break

            gap = self.quality_checker.find_gaps(query, evidence_chunks, self.router)
            if not gap.suggested_queries:
                break

            # Gather more evidence for missing topics
            for sub_query in gap.suggested_queries[:2]:
                new_evidence = await self._gather_evidence(sub_query, 3)
                new_chunks = [
                    EvidenceChunk(
                        content=e.get("content", e.get("text", "")),
                        source=e.get("source", "unknown"),
                        source_url=e.get("url", e.get("source_url", "")),
                        relevance=e.get("relevance_score", e.get("score", 0.5)) * 0.8,
                    )
                    for e in new_evidence
                ]
                evidence_chunks.extend(new_chunks)
                all_evidence.extend(new_evidence)

            # Refine draft
            draft = await self.draft_builder.refine_draft(draft, evidence_chunks[-4:])

            # Recheck sufficiency
            sufficient, confidence, reason = self.quality_checker.has_sufficient_evidence(evidence_chunks)
            result["confidence"] = confidence
            result["iterations"] = iteration + 1

            result["steps"].append({
                "step": f"refine_{iteration + 1}",
                "new_evidence": len(new_evidence) if 'new_evidence' in dir() else 0,
                "confidence": confidence,
            })
            logger.info(f"[ResearchAgent] Refine {iteration + 1}: confidence={confidence:.2f}")

        # Step 5: Build final report
        report_parts = []
        for title, content in draft.sections.items():
            report_parts.append(f"## {title}\n{content}")

        # If no sections, generate from evidence
        if not report_parts and self.router:
            evidence_text = "\n".join([
                f"[{e.source}] {e.content[:500]}"
                for e in evidence_chunks[:8]
            ])
            prompt = f"""Create a comprehensive research report about: {query}

Evidence:
{evidence_text}

Provide a well-structured report with: overview, key findings, detailed analysis, and conclusions."""
            try:
                gen_result = await self.router.generate(
                    prompt=prompt,
                    model="qwen2.5:7b",
                    system_prompt="You write research reports based on evidence.",
                )
                report_parts.append(gen_result.get("text", ""))
            except Exception as e:
                logger.error(f"Report generation failed: {e}")

        report = "\n\n".join(report_parts)

        # Step 6: Add citations
        citations = self.citation_formatter.format_citations(evidence_chunks)
        report_with_citations = self.citation_formatter.add_citations_to_text(report, citations)

        result["report"] = report_with_citations
        result["citations"] = citations
        result["total_latency_sec"] = round(time.time() - start, 2)

        logger.info(
            f"[ResearchAgent] Done in {result['total_latency_sec']}s, "
            f"{len(citations)} citations, confidence={confidence:.2f}"
        )

        return result

    async def _gather_evidence(self, query: str, max_count: int) -> List[Dict[str, Any]]:
        """Gather evidence from all available sources."""
        evidence = []
        tasks = []

        # Source 1: Vector store
        if self.vector_store:
            async def from_vector():
                try:
                    results = await self.vector_store.hybrid_query(query, top_k=max_count)
                    return [
                        {
                            "text": r.text,
                            "source": f"knowledge_base",
                            "source_url": "",
                            "relevance_score": r.score,
                        }
                        for r in results
                    ]
                except Exception as e:
                    logger.warning(f"Vector store error: {e}")
                    return []
            tasks.append(from_vector())

        # Source 2: MCP bridge
        if self.mcp_bridge:
            async def from_mcp():
                try:
                    mcp_result = await self.mcp_bridge.process(query, auto_execute=True)
                    items = []
                    for exec_ in mcp_result.get("executions", []):
                        if exec_.get("status") == "completed" and exec_.get("result"):
                            results_data = exec_["result"].get("results", [])
                            for r in results_data:
                                items.append({
                                    "text": r.get("snippet", ""),
                                    "source": r.get("url", "web_search"),
                                    "source_url": r.get("url", ""),
                                    "relevance_score": 0.7,
                                })
                    return items
                except Exception as e:
                    logger.warning(f"MCP error: {e}")
                    return []
            tasks.append(from_mcp())

        # Run all sources in parallel
        if tasks:
            results = await asyncio.gather(*tasks, return_exceptions=True)
            for res in results:
                if isinstance(res, list):
                    evidence.extend(res)

        # Source 3: Internet search (Tavily / web) — only when local RAG thin
        # or to enrich evidence for broad / fresh topics.
        if self.internet_search and len(evidence) < max_count:
            try:
                web_items = await self.internet_search.search(
                    query, max_results=max(1, max_count - len(evidence))
                )
                for item in web_items:
                    evidence.append({
                        "text": item.content,
                        "source": item.source or "web",
                        "source_url": item.source,
                        "relevance_score": item.relevance_score,
                        "metadata": getattr(item, "metadata", {}),
                    })
            except Exception as e:
                logger.warning(f"Internet search error: {e}")

        # Deduplicate and limit
        seen = set()
        unique_evidence = []
        for item in evidence:
            content_hash = item.get("text", "")[:100]
            if content_hash not in seen:
                seen.add(content_hash)
                unique_evidence.append(item)

        unique_evidence.sort(key=lambda x: x.get("relevance_score", 0), reverse=True)
        return unique_evidence[:max_count]


# ============================================================================
# Convenience API
# ============================================================================

_default_synthesis_agent: Optional[SynthesisResearchAgent] = None


def get_synthesis_agent(router=None, vector_store=None, mcp_bridge=None, internet_search=None) -> SynthesisResearchAgent:
    """Get singleton synthesis agent."""
    global _default_synthesis_agent
    if _default_synthesis_agent is None:
        _default_synthesis_agent = SynthesisResearchAgent(
            router=router,
            vector_store=vector_store,
            mcp_bridge=mcp_bridge,
            internet_search=internet_search,
        )
    return _default_synthesis_agent