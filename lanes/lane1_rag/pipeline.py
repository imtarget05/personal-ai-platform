"""LANE 1 — RAG Pipeline với CRAG + Self-RAG Persistence.

Dựa trên 6 kiến trúc RAG:
1. Simple RAG — Retrieve → Generate
2. Hybrid RAG — Semantic + Keyword + Rerank
3. Corrective RAG (CRAG) — Relevance scoring + Fallback search
4. Self-RAG — Self-critique + Iterative retrieval
5. Graph RAG — Entity/Relationship graph traversal
6. Agentic RAG — Multi-tool routing + Validation

Persistence: Mọi retrieval, critique, và state được lưu vào Redis + Postgres
để phục hồi khi crash.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "packages", "shared-python"))

from shared.config import get_settings
from shared.redis_client import get_redis
from shared.qdrant_client import get_qdrant
from shared.db import get_db

LOGGER = logging.getLogger(__name__)


@dataclass
class RetrievalResult:
    """Kết quả retrieval với metadata."""
    content: str
    score: float
    source: str
    metadata: Dict[str, Any] = field(default_factory=dict)
    retrieved_at: float = field(default_factory=time.time)


@dataclass
class RAGCheckpoint:
    """Checkpoint cho phép phục hồi sau crash."""
    session_id: str
    query: str
    strategy: str
    retrieved_chunks: List[RetrievalResult]
    generated_answer: str
    critique_score: float
    iteration: int
    status: str  # "running" | "completed" | "failed"
    timestamp: float = field(default_factory=time.time)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "session_id": self.session_id,
            "query": self.query,
            "strategy": self.strategy,
            "retrieved_chunks": [
                {"content": c.content, "score": c.score, "source": c.source}
                for c in self.retrieved_chunks
            ],
            "generated_answer": self.generated_answer,
            "critique_score": self.critique_score,
            "iteration": self.iteration,
            "status": self.status,
            "timestamp": self.timestamp,
        }


class RAGPipeline:
    """Hybrid RAG với CRAG fallback và Self-RAG critique."""

    def __init__(self, vector_db=None, llm=None, strategy: str = None):
        self.settings = get_settings()
        self.strategy = strategy or self.settings.rag_strategy
        self.vector_db = vector_db
        self.llm = llm
        self._redis = None
        self._db = None
        self._qdrant = None

    async def _init_clients(self):
        if self._redis is None:
            self._redis = await get_redis()
        if self._db is None:
            self._db = await get_db()
        if self._qdrant is None:
            self._qdrant = await get_qdrant()

    # ═══════════════════════════════════════════════════════════════
    # 1. Simple RAG — Retrieve top-k → Generate
    # ═══════════════════════════════════════════════════════════════

    async def _simple_retrieve(self, query: str, top_k: int = 5) -> List[RetrievalResult]:
        """Dense vector search."""
        await self._init_clients()
        try:
            from sentence_transformers import SentenceTransformer
            encoder = SentenceTransformer('all-MiniLM-L6-v2')
            vector = encoder.encode(query).tolist()
            results = await self._qdrant.search(vector=vector, limit=top_k)
            return [
                RetrievalResult(
                    content=r["payload"].get("content", ""),
                    score=r["score"],
                    source=r["payload"].get("metadata", {}).get("source", "unknown"),
                    metadata=r["payload"].get("metadata", {}),
                )
                for r in results
            ]
        except Exception as e:
            LOGGER.warning(f"Vector search failed: {e}. Using fallback keyword search.")
            return await self._keyword_search(query, top_k)

    # ═══════════════════════════════════════════════════════════════
    # 2. Hybrid RAG — Semantic + Keyword + Rerank
    # ═══════════════════════════════════════════════════════════════

    async def _hybrid_retrieve(self, query: str, top_k: int = 5) -> List[RetrievalResult]:
        """Kết hợp semantic search và keyword search, sau đó rerank."""
        # Lấy kết quả từ cả 2 phương pháp
        semantic_results = await self._simple_retrieve(query, top_k=top_k * 2)
        keyword_results = await self._keyword_search(query, top_k=top_k * 2)
        
        # Merge và deduplicate
        all_results = {r.content: r for r in semantic_results + keyword_results}
        merged = list(all_results.values())
        
        # Rerank dựa trên kết hợp score
        for r in merged:
            if r in semantic_results and r in keyword_results:
                r.score = r.score * 0.6 + 0.4  # Boost nếu xuất hiện ở cả 2
        
        merged.sort(key=lambda x: x.score, reverse=True)
        return merged[:top_k]

    async def _keyword_search(self, query: str, top_k: int = 5) -> List[RetrievalResult]:
        """Fallback keyword search qua Postgres."""
        rows = await self._db.fetch(
            "SELECT content, metadata FROM messages WHERE content ILIKE $1 LIMIT $2",
            f"%{query}%", top_k
        )
        return [
            RetrievalResult(
                content=r["content"],
                score=0.5,  # Default score for keyword match
                source=r["metadata"].get("source", "postgres"),
                metadata=r["metadata"],
            )
            for r in rows
        ]

    # ═══════════════════════════════════════════════════════════════
    # 3. Corrective RAG (CRAG) — Relevance scoring + Fallback
    # ═══════════════════════════════════════════════════════════════

    async def _crag_retrieve(self, query: str, top_k: int = 5) -> Tuple[List[RetrievalResult], bool]:
        """CRAG: Kiểm tra relevance, nếu thấp thì fallback search."""
        results = await self._hybrid_retrieve(query, top_k=top_k)
        
        # Tính average relevance score
        avg_score = sum(r.score for r in results) / len(results) if results else 0
        threshold = self.settings.quality_threshold
        
        if avg_score < threshold:
            LOGGER.info(f"CRAG: Relevance {avg_score:.2f} < threshold {threshold}. Triggering fallback search.")
            # Fallback: Rewrite query và search lại
            rewritten = await self._rewrite_query(query)
            fallback_results = await self._hybrid_retrieve(rewritten, top_k=top_k)
            # Kết hợp cả 2
            combined = {r.content: r for r in results + fallback_results}
            return list(combined.values())[:top_k], True
        
        return results, False

    async def _rewrite_query(self, query: str) -> str:
        """Rewrite query để cải thiện retrieval."""
        # Simple expansion: thêm synonyms
        expansions = {
            "AI": "artificial intelligence machine learning",
            "RAG": "retrieval augmented generation vector search",
            "agent": "autonomous agent bot automation",
        }
        rewritten = query
        for term, expansion in expansions.items():
            if term.lower() in query.lower():
                rewritten += f" {expansion}"
        return rewritten

    # ═══════════════════════════════════════════════════════════════
    # 4. Self-RAG — Self-critique + Iterative retrieval
    # ═══════════════════════════════════════════════════════════════

    async def _self_rag_generate(self, query: str, chunks: List[RetrievalResult]) -> Tuple[str, float]:
        """Generate answer và self-critique."""
        context = "\n\n".join([f"[{i+1}] {c.content}" for i, c in enumerate(chunks)])
        prompt = f"""Dựa trên context sau, trả lời câu hỏi:

Context:
{context}

Câu hỏi: {query}

Trả lời:"""
        
        # Generate (dùng LLM router hoặc local Ollama)
        answer = await self._generate(prompt)
        
        # Self-critique: Đánh giá quality
        critique_prompt = f"""Đánh giá câu trả lời sau (0-1):

Câu hỏi: {query}
Trả lời: {answer}

Tiêu chí:
- Có trả lời đúng câu hỏi không?
- Có dựa trên context không?
- Có đầy đủ thông tin không?

Chỉ trả về 1 số từ 0-1."""
        
        critique_raw = await self._generate(critique_prompt)
        try:
            critique_score = float(critique_raw.strip())
        except ValueError:
            critique_score = 0.5
        
        return answer, critique_score

    # ═══════════════════════════════════════════════════════════════
    # 5. Graph RAG — Entity/Relationship traversal
    # ═══════════════════════════════════════════════════════════════

    async def _graph_rag_retrieve(self, query: str, top_k: int = 5) -> List[RetrievalResult]:
        """Graph RAG: Tìm entities trong query, traverse relationships."""
        # Extract entities (đơn giản: từ khóa dài)
        entities = [w for w in query.split() if len(w) > 4]
        
        # Tìm chunks chứa entities
        entity_results = []
        for entity in entities[:3]:  # Top 3 entities
            results = await self._keyword_search(entity, top_k=3)
            entity_results.extend(results)
        
        # Deduplicate
        seen = set()
        final = []
        for r in entity_results:
            if r.content not in seen:
                seen.add(r.content)
                final.append(r)
        
        return final[:top_k]

    # ═══════════════════════════════════════════════════════════════
    # 6. Agentic RAG — Multi-tool routing + Validation
    # ═══════════════════════════════════════════════════════════════

    async def _agentic_rag(self, query: str) -> Dict[str, Any]:
        """Agentic RAG: Router chọn tool phù hợp, validate kết quả."""
        # Determine intent để chọn tool
        if any(kw in query.lower() for kw in ["code", "lập trình", "python", "bug"]):
            tool = "code_search"
        elif any(kw in query.lower() for kw in ["news", "tin tức", "báo"]):
            tool = "news_search"
        else:
            tool = "knowledge_base"
        
        LOGGER.info(f"Agentic RAG: Routing to {tool}")
        
        if tool == "news_search":
            # Query news database
            rows = await self._db.fetch(
                "SELECT title, description, url FROM articles ORDER BY created_at DESC LIMIT 5"
            )
            chunks = [
                RetrievalResult(
                    content=f"{r['title']}: {r['description']}",
                    score=1.0,
                    source=r["url"],
                )
                for r in rows
            ]
        else:
            chunks = await self._hybrid_retrieve(query, top_k=5)
        
        answer, score = await self._self_rag_generate(query, chunks)
        
        # Validate
        validated = score >= self.settings.quality_threshold
        
        return {
            "answer": answer,
            "tool_used": tool,
            "chunks": chunks,
            "critique_score": score,
            "validated": validated,
        }

    # ═══════════════════════════════════════════════════════════════
    # Main Pipeline — với Persistence
    # ═══════════════════════════════════════════════════════════════

    async def execute(self, query: str, session_id: str = None) -> Dict[str, Any]:
        """Main RAG pipeline với checkpointing."""
        await self._init_clients()
        session_id = session_id or f"rag_{hashlib.md5(query.encode()).hexdigest()[:8]}"
        
        # Check if there's a checkpoint to resume
        checkpoint = await self._load_checkpoint(session_id)
        if checkpoint and checkpoint.status == "running":
            LOGGER.info(f"Resuming RAG from checkpoint: {session_id}")
            return await self._resume_from_checkpoint(checkpoint)
        
        # Create new checkpoint
        checkpoint = RAGCheckpoint(
            session_id=session_id,
            query=query,
            strategy=self.strategy,
            retrieved_chunks=[],
            generated_answer="",
            critique_score=0.0,
            iteration=0,
            status="running",
        )
        
        try:
            # Step 1: Retrieve based on strategy
            if self.strategy == "agentic":
                result = await self._agentic_rag(query)
                checkpoint.retrieved_chunks = result["chunks"]
                checkpoint.generated_answer = result["answer"]
                checkpoint.critique_score = result["critique_score"]
            else:
                # CRAG + Self-RAG hybrid
                chunks, fallback_used = await self._crag_retrieve(query, top_k=5)
                checkpoint.retrieved_chunks = chunks
                await self._save_checkpoint(checkpoint)
                
                # Step 2: Generate with self-critique
                answer, score = await self._self_rag_generate(query, chunks)
                checkpoint.generated_answer = answer
                checkpoint.critique_score = score
                checkpoint.iteration += 1
                
                # Step 3: Iterative refinement nếu score thấp
                max_iter = self.settings.max_retries
                while score < self.settings.quality_threshold and checkpoint.iteration < max_iter:
                    LOGGER.info(f"Self-RAG iteration {checkpoint.iteration}: score={score:.2f}")
                    # Retrieve more chunks
                    more_chunks = await self._hybrid_retrieve(query, top_k=10)
                    checkpoint.retrieved_chunks = more_chunks
                    answer, score = await self._self_rag_generate(query, more_chunks)
                    checkpoint.generated_answer = answer
                    checkpoint.critique_score = score
                    checkpoint.iteration += 1
                    await self._save_checkpoint(checkpoint)
                
                result = {
                    "answer": answer,
                    "chunks": chunks,
                    "critique_score": score,
                    "fallback_used": fallback_used,
                    "iterations": checkpoint.iteration,
                }
            
            checkpoint.status = "completed"
            await self._save_checkpoint(checkpoint)
            await self._save_to_history(session_id, query, result)
            
            return result
            
        except Exception as e:
            LOGGER.error(f"RAG pipeline failed: {e}")
            checkpoint.status = "failed"
            await self._save_checkpoint(checkpoint)
            raise

    # ═══════════════════════════════════════════════════════════════
    # Persistence Layer
    # ═══════════════════════════════════════════════════════════════

    async def _save_checkpoint(self, checkpoint: RAGCheckpoint):
        """Lưu checkpoint vào Redis (fast) + Postgres (durable)."""
        data = json.dumps(checkpoint.to_dict())
        # Redis: fast access, 1 hour TTL
        await self._redis.set(f"rag_checkpoint:{checkpoint.session_id}", data, ex=3600)
        # Postgres: durable storage
        await self._db.execute(
            """
            INSERT INTO rag_checkpoints (session_id, data, status, updated_at)
            VALUES ($1, $2, $3, NOW())
            ON CONFLICT (session_id) DO UPDATE
            SET data = $2, status = $3, updated_at = NOW()
            """,
            checkpoint.session_id, data, checkpoint.status
        )

    async def _load_checkpoint(self, session_id: str) -> Optional[RAGCheckpoint]:
        """Tải checkpoint từ Redis hoặc Postgres."""
        # Thử Redis trước
        data = await self._redis.get(f"rag_checkpoint:{session_id}")
        if data:
            return self._parse_checkpoint(json.loads(data))
        
        # Fallback Postgres
        row = await self._db.fetchrow(
            "SELECT data FROM rag_checkpoints WHERE session_id = $1", session_id
        )
        if row:
            return self._parse_checkpoint(json.loads(row["data"]))
        return None

    def _parse_checkpoint(self, data: Dict) -> RAGCheckpoint:
        return RAGCheckpoint(
            session_id=data["session_id"],
            query=data["query"],
            strategy=data["strategy"],
            retrieved_chunks=[
                RetrievalResult(content=c["content"], score=c["score"], source=c["source"])
                for c in data.get("retrieved_chunks", [])
            ],
            generated_answer=data["generated_answer"],
            critique_score=data["critique_score"],
            iteration=data["iteration"],
            status=data["status"],
            timestamp=data["timestamp"],
        )

    async def _resume_from_checkpoint(self, checkpoint: RAGCheckpoint) -> Dict[str, Any]:
        """Phục hồi từ checkpoint sau crash."""
        LOGGER.info(f"Resuming RAG for {checkpoint.session_id} at iteration {checkpoint.iteration}")
        # Tiếp tục từ where we left off
        if checkpoint.status == "completed":
            return {
                "answer": checkpoint.generated_answer,
                "chunks": checkpoint.retrieved_chunks,
                "critique_score": checkpoint.critique_score,
                "resumed_from_checkpoint": True,
            }
        # Nếu đang running, thử lại retrieval
        return await self.execute(checkpoint.query, checkpoint.session_id)

    async def _save_to_history(self, session_id: str, query: str, result: Dict[str, Any]):
        """Lưu RAG history vào Postgres cho long-term memory."""
        await self._db.execute(
            """
            INSERT INTO rag_history (session_id, query, answer, chunks_count, score, created_at)
            VALUES ($1, $2, $3, $4, $5, NOW())
            """,
            session_id, query, result["answer"], len(result.get("chunks", [])), result.get("critique_score", 0)
        )

    async def _generate(self, prompt: str) -> str:
        """Generate text using LLM router or Ollama."""
        try:
            # Try Ollama first
            import httpx
            async with httpx.AsyncClient(timeout=30.0) as client:
                resp = await client.post(
                    f"{self.settings.ollama_base_url}/api/generate",
                    json={
                        "model": self.settings.ollama_model,
                        "prompt": prompt,
                        "stream": False,
                        "options": {"temperature": 0.3},
                    }
                )
                resp.raise_for_status()
                return resp.json().get("response", "").strip()
        except Exception as e:
            LOGGER.warning(f"Ollama generation failed: {e}. Using mock fallback.")
            return f"[MOCK] Generated answer for: {prompt[:50]}..."


async def test_rag():
    """Test RAG pipeline with persistence."""
    pipeline = RAGPipeline(strategy="hybrid")
    result = await pipeline.execute("AI agents tự động hóa như thế nào?")
    print(f"Answer: {result['answer'][:200]}...")
    print(f"Score: {result['critique_score']}")
    print(f"Chunks: {len(result['chunks'])}")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(test_rag())
