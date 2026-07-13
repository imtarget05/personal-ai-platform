"""LANE 1 — Contextual Retriever (prefix + chunk + BM25 + vector).

Mục tiêu:
- Doc + template -> LLM -> 1 câu prefix ngắn -> chunk + BM25 + vector embedding.
- Truy vấn: hybrid BM25 + vector trên prefix+chunk, fit context window.
- Multi-user: có thể lọc theo user_id payload.
"""

from __future__ import annotations

import hashlib
import json
import logging
import math
import os
import re
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

import sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "packages", "shared-python"))

from shared.config import get_settings
from shared.redis_client import get_redis
from shared.qdrant_client import get_qdrant
from shared.db import get_db

LOGGER = logging.getLogger(__name__)


@dataclass
class ContextualChunk:
    id: str
    prefix_text: str
    chunk_text: str
    bm25_text: str
    embedding: List[float]
    meta: Dict[str, Any] = field(default_factory=dict)

    def content(self) -> str:
        return f"{self.prefix_text}\n\n{self.chunk_text}"

    def to_payload(self) -> Dict[str, Any]:
        return {
            "prefix_text": self.prefix_text,
            "chunk_text": self.chunk_text,
            "bm25_text": self.bm25_text,
            "content": self.content(),
            "meta": self.meta,
        }


class ContextualRetriever:
    """
    Contextual chunk builder + Hybrid retriever.
    - Lưu/đọc Postgres table `contextual_chunks` (tsvector + vector).
    - Upsert Qdrant collection `contextual_chunks` (cùng tên).
    - Sinh prefix ngắn qua LLM fallback Ollama hoặc mock.
    - BM25 tận dụng tsvector index.
    """

    def __init__(
        self,
        qdrant_client=None,
        db=None,
        redis_client=None,
        llm_client=None,
        collection_name: str = "contextual_chunks",
        embedding_dim: int = 384,
    ):
        self.settings = get_settings()
        self.collection_name = collection_name
        self.embedding_dim = int(os.getenv("EMBEDDING_DIMENSION", embedding_dim))
        self._qdrant = qdrant_client
        self._db = db
        self._redis = redis_client
        self._llm = llm_client

    async def _init_clients(self):
        if self._qdrant is None:
            self._qdrant = await get_qdrant()
        if self._db is None:
            self._db = await get_db()
        if self._redis is None:
            self._redis = await get_redis()

    # ═══════════════════════════════════════════════════════════════
    # 1. Document + Template -> Prefix
    # ═══════════════════════════════════════════════════════════════

    async def build_contextual_chunk(
        self,
        doc: str,
        template: str,
        user_id: Optional[str] = None,
        max_prefix_tokens: int = 40,
    ) -> ContextualChunk:
        """
        Sinh prefix ngắn mô tả mục đích sử dụng doc + template.
        Prefix ngắn để vừa vector + bm25 mà không tốn context.
        """
        prefix = await self._generate_prefix(doc, template, max_prefix_tokens=max_prefix_tokens)

        # Chunk doc theo kích thước đã biết trong env/default.
        chunk_text = doc
        chunk_size = int(os.getenv("RAG_CHUNK_SIZE", 500))
        chunk_overlap = int(os.getenv("RAG_CHUNK_OVERLAP", 50))
        if len(chunk_text) > chunk_size:
            chunk_text = chunk_text[:chunk_size]

        # BM25 text: prefix + chunk -> chuỗi tiếng Việt lowercase, bỏ dấu nhẹ bằng unaccent logic đơn giản.
        bm25_text = self._to_bm25_text(prefix, chunk_text)

        chunk_id = hashlib.md5(f"{user_id or 'global'}:{prefix}:{chunk_text}".encode()).hexdigest()[:12]
        meta = {
            "user_id": user_id or "global",
            "template": template,
            "source": "doc_template_v1",
        }

        return ContextualChunk(
            id=chunk_id,
            prefix_text=prefix,
            chunk_text=chunk_text,
            bm25_text=bm25_text,
            embedding=[],
            meta=meta,
        )

    async def _generate_prefix(self, doc: str, template: str, max_prefix_tokens: int = 40) -> str:
        prompt = (
            "Bạn là trợ lý biên tập nội dung. Hãy đọc tài liệu và mẫu bên dưới, "
            "rồi viết 1 câu ngắn (<= 30 từ) diễn tả mục đích/nội dung chính của đầu ra."
            " Không giải thích thêm.\n\n"
            f"TÀI LIỆU:\n{doc[:1200]}\n\n"
            f"MẪU:\n{template[:1200]}\n\n"
            "MỞ ĐẦU NGẮN:"
        )
        try:
            text = await self._call_llm(prompt)
        except Exception as e:
            LOGGER.warning("Prefix LLM failed: %s", e)
            text = self._fallback_prefix(template, doc)

        text = text.strip().strip('"').strip("'").strip()
        words = text.split()
        if len(words) > max_prefix_tokens:
            text = " ".join(words[:max_prefix_tokens])
        return text or self._fallback_prefix(template, doc)

    def _fallback_prefix(self, template: str, doc: str) -> str:
        # Lấy chủ đề từ template/domain word đơn giản.
        text = f"Tạo đầu ra theo mẫu: {template[:80]} | dựa trên tài liệu {(doc[:60] or 'custom')}"
        return re.sub(r"\s+", " ", text).strip()[:180]

    def _to_bm25_text(self, prefix: str, chunk: str) -> str:
        # Giữ nguyên dấu; DB layer dùng unaccent extension khi build tsvector.
        # Chỉ lowercase + collapse whitespace để chuẩn hóa input.
        raw = f"{prefix} {chunk}"
        raw = raw.lower()
        raw = re.sub(r"\s+", " ", raw).strip()
        return raw

    async def _call_llm(self, prompt: str) -> str:
        if self._llm is not None:
            try:
                return await self._llm.generate(prompt)
            except Exception:
                pass
        # Fallback Ollama direct
        base_url = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
        model = os.getenv("OLLAMA_MODEL", "qwen2.5:14b")
        try:
            import httpx
            async with httpx.AsyncClient(timeout=20.0) as client:
                resp = await client.post(
                    f"{base_url}/api/generate",
                    json={"model": model, "prompt": prompt, "stream": False, "options": {"temperature": 0.2}},
                )
                resp.raise_for_status()
                return resp.json().get("response", "")
        except Exception:
            return ""

    # ═══════════════════════════════════════════════════════════════
    # 2. Indexing -> Postgres (tsvector) + Qdrant (vector)
    # ═══════════════════════════════════════════════════════════════

    async def ensure_schema(self):
        await self._init_clients()
        await self._db.execute(
            """
            CREATE EXTENSION IF NOT EXISTS unaccent;
            CREATE EXTENSION IF NOT EXISTS pg_trgm;
            CREATE TABLE IF NOT EXISTS contextual_chunks (
                id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                prefix_text TEXT NOT NULL,
                chunk_text TEXT NOT NULL,
                bm25_text TEXT NOT NULL,
                bm25_index TSVECTOR GENERATED ALWAYS AS (to_tsvector('simple', unaccent(bm25_text))) STORED,
                embedding VECTOR(384),
                meta JSONB DEFAULT '{}'::jsonb,
                created_at TIMESTAMPTZ DEFAULT NOW()
            );
            CREATE INDEX IF NOT EXISTS idx_contextual_chunks_user ON contextual_chunks(user_id);
            CREATE INDEX IF NOT EXISTS idx_contextual_chunks_bm25 ON contextual_chunks USING GIN (bm25_index);
            CREATE INDEX IF NOT EXISTS idx_contextual_chunks_embedding ON contextual_chunks USING ivfflat (embedding vector_cosine_ops);
            """
        )
        # Ensure Qdrant collection exists with correct dim
        try:
            if hasattr(self._qdrant, "_client") and self._qdrant._client is not None:
                from qdrant_client.models import Distance, VectorParams
                self._qdrant._client.create_collection(
                    collection_name=self.collection_name,
                    vectors_config=VectorParams(size=self.embedding_dim, distance=Distance.COSINE),
                )
        except Exception:
            pass

    async def index_contextual_chunk(self, chunk: ContextualChunk) -> Dict[str, Any]:
        await self.ensure_schema()
        if not chunk.embedding:
            chunk.embedding = await self._encode(chunk.content())

        # Postgres durable storage
        await self._db.execute(
            """
            INSERT INTO contextual_chunks (id, user_id, prefix_text, chunk_text, bm25_text, embedding, meta)
            VALUES ($1, $2, $3, $4, $5, $6, $7)
            ON CONFLICT (id) DO UPDATE SET
                prefix_text = EXCLUDED.prefix_text,
                chunk_text = EXCLUDED.chunk_text,
                bm25_text = EXCLUDED.bm25_text,
                embedding = EXCLUDED.embedding,
                meta = EXCLUDED.meta
            """,
            chunk.id,
            chunk.meta.get("user_id", "global"),
            chunk.prefix_text,
            chunk.chunk_text,
            chunk.bm25_text,
            chunk.embedding,
            json.dumps(chunk.meta),
        )

        # Qdrant index
        await self._qdrant.upsert(
            id=chunk.id,
            vector=chunk.embedding,
            payload=chunk.to_payload(),
        )
        return {"chunk_id": chunk.id, "status": "indexed"}

    # ═══════════════════════════════════════════════════════════════
    # 3. Hybrid retrieval: BM25 + Vector + Rerank + context fit
    # ═══════════════════════════════════════════════════════════════

    async def retrieve(self, query: str, top_k: int = 5, user_id: Optional[str] = None) -> List[Dict[str, Any]]:
        await self.ensure_schema()
        user_filter = user_id or "global"

        encoded_query = await self._encode(query)
        qdrant_results = await self._qdrant.search(vector=encoded_query, limit=top_k * 2)

        keyword_rows = await self._keyword_search(query, top_k * 2, user_filter)

        # Map: id -> result
        merged: Dict[str, Dict[str, Any]] = {}

        for r in qdrant_results:
            pid = str(r.get("id"))
            payload = r.get("payload", {}) or {}
            merged[pid] = {
                "id": pid,
                "prefix_text": payload.get("prefix_text", ""),
                "chunk_text": payload.get("chunk_text", ""),
                "content": payload.get("content", ""),
                "bm25_text": payload.get("bm25_text", ""),
                "vector_score": float(r.get("score", 0)),
                "bm25_score": 0.0,
                "meta": payload.get("meta", {}),
            }

        keyword_hits = 0
        for row in keyword_rows:
            cid = row["id"]
            merged[cid] = {
                "id": cid,
                "prefix_text": row["prefix_text"],
                "chunk_text": row["chunk_text"],
                "content": f"{row['prefix_text']}\n\n{row['chunk_text']}",
                "bm25_text": row["bm25_text"],
                "vector_score": merged.get(cid, {}).get("vector_score", 0.0),
                "bm25_score": float(row["bm25_score"] or 0.0),
                "meta": row["meta"] or {},
            }
            keyword_hits += 1

        # Rerank: favor appearing in both sources and normalize
        for item in merged.values():
            vs = item.get("vector_score", 0.0)
            ks = item.get("bm25_score", 0.0)
            item["combined_score"] = (vs * 0.6) + (ks * 0.4)
            if vs > 0 and ks > 0:
                item["combined_score"] += 0.05

        final = sorted(merged.values(), key=lambda x: x.get("combined_score", 0.0), reverse=True)

        # Limit, deduplicate by id, preserve top_k
        seen = set()
        results: List[Dict[str, Any]] = []
        for r in final:
            if r["id"] not in seen:
                seen.add(r["id"])
                results.append(r)
            if len(results) >= top_k:
                break

        return results

    async def _keyword_search(self, query: str, top_k: int, user_filter: str) -> List[Dict[str, Any]]:
        q = self._to_bm25_text("", query)
        lexeme = " | ".join(q.split())
        if not lexeme.strip():
            return []
        rows = await self._db.fetch(
            """
            SELECT id, prefix_text, chunk_text, bm25_text, meta,
                   ts_rank(bm25_index, websearch_to_tsquery('simple', $1)) AS bm25_score
            FROM contextual_chunks
            WHERE user_id = $2
            ORDER BY bm25_score DESC
            LIMIT $3
            """,
            lexeme,
            user_filter,
            top_k,
        )
        return [dict(r) for r in rows]

    async def _encode(self, text: str) -> List[float]:
        # Prefer SentenceTransformers if available
        try:
            from sentence_transformers import SentenceTransformer
            encoder = SentenceTransformer('all-MiniLM-L6-v2')
            return encoder.encode(text).tolist()
        except Exception:
            pass
        # Fallback Ollama embeddings
        base_url = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
        # Many Ollama setups don't ship a default embedding model. Use a lightweight
        # sentence-embedding-capable model if present, otherwise fallback to pseudo-vector.
        model = os.getenv("OLLAMA_EMBEDDING_MODEL", "nomic-embed-text")
        try:
            import httpx
            async with httpx.AsyncClient(timeout=20.0) as client:
                resp = await client.post(
                    f"{base_url}/api/embeddings",
                    json={"model": model, "prompt": text},
                )
                resp.raise_for_status()
                vec = resp.json().get("embedding") or []
                if vec:
                    return vec
        except Exception:
            pass
        # Fallback deterministic pseudo-vector
        return self._pseudo_vector(text)

    def _pseudo_vector(self, text: str, dim: Optional[int] = None) -> List[float]:
        d = dim if dim is not None else self.embedding_dim
        v = []
        seed = sum(ord(c) for c in text)
        x = (seed % 1000) / 1000.0 + 0.1
        for _ in range(d):
            x = (x * 9301 + 49297) % 233280
            v.append(x / 233280.0)
        return v

    # ═══════════════════════════════════════════════════════════════
    # 4. Fit context window trước khi đưa prompt
    # ═══════════════════════════════════════════════════════════════

    @staticmethod
    def fit_context_window(results: List[Dict[str, Any]], prompt_head: str, limit_tokens: int) -> Tuple[str, List[str]]:
        """
        Cắt bớt top results nếu tổng prompt > limit.
        Trả về prompt đã cắt và danh sách id đã dùng.
        """
        parts = [prompt_head]
        used: List[str] = []
        tokens = len(prompt_head.split())
        for r in results:
            snippet = r.get("content", "")[:1000]
            chunk_tokens = len(snippet.split())
            if tokens + chunk_tokens > limit_tokens:
                break
            used.append(r["id"])
            parts.append(f"[chunk] {snippet}")
            tokens += chunk_tokens
        return "\n\n".join(parts), used


async def test_contextual_retriever():
    retriever = ContextualRetriever()
    chunk = await retriever.build_contextual_chunk(
        doc="Python FastAPI hỗ trợ async, dependency injection, tự động docs.",
        template="Viết hướng dẫn triển khai API Gateway.",
        user_id="user_1",
    )
    status = await retriever.index_contextual_chunk(chunk)
    print("INDEXED", status)

    results = await retriever.retrieve("cách triển khai api gateway nhanh", top_k=3, user_id="user_1")
    print("RESULTS", results)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    import asyncio
    asyncio.run(test_contextual_retriever())
