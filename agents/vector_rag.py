#!/usr/bin/env python3
"""
Vector RAG — Query/Key/Value Embedding System
==============================================

Implements Q/K/V vector retrieval:
  - Token → embedding vector → sinh 3 vectors:
      * Query: đang tìm thông tin gì
      * Key: chứa loại thông tin gì
      * Value: thông tin thật sự
  - Q-K attention scoring for retrieval
  - Dense + sparse hybrid search
  - Chunking with overlapping windows
  - Contextual Retrieval: Doc + mẫu -> LLM -> viết 1 câu ngắn dán thẳng đầu mẫu -> vector ngữ nghĩa + BM25 keyword
"""

import asyncio
import hashlib
import json
import logging
import math
import os
import re
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple
from collections import Counter

logger = logging.getLogger(__name__)


# ============================================================================
# Data Models
# ============================================================================

@dataclass
class TextChunk:
    """A chunk of text with metadata."""
    id: str
    text: str
    source: str = ""
    metadata: Dict[str, Any] = field(default_factory=dict)
    embedding: Optional[List[float]] = None
    start_char: int = 0
    end_char: int = 0

    # Contextual Retrieval fields
    context_summary: str = ""     # LLM-generated 1-câu ngắn về chunk context
    full_context: str = ""        # Toàn bộ text kèm summary (dùng để embed)


@dataclass
class QKVVector:
    """Query/Key/Value triple vectors."""
    id: str
    query_vector: List[float]      # Q: what is being searched
    key_vector: List[float]        # K: what type of info it contains
    value_vector: List[float]      # V: the actual information
    source_chunk_id: str = ""
    text: str = ""
    context_text: str = ""         # Text đã enriched với context summary (dùng để embed)
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class RetrievalResult:
    """Result from a vector search."""
    chunk_id: str
    text: str
    score: float
    source: str = ""
    metadata: Dict[str, Any] = field(default_factory=dict)
    rank: int = 0
    context_summary: str = ""


# ============================================================================
# Text Chunker — Parse & Chunk
# ============================================================================

class TextChunker:
    """
    Chunks text into overlapping segments.
    Supports: paragraph, sentence, token, and recursive splitting.
    """

    def __init__(
        self,
        chunk_size: int = 512,
        chunk_overlap: int = 64,
        chunking_strategy: str = "paragraph",
    ):
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self.chunking_strategy = chunking_strategy

    def chunk(self, text: str, source: str = "") -> List[TextChunk]:
        """Split text into overlapping chunks."""
        if self.chunking_strategy == "paragraph":
            return self._chunk_by_paragraph(text, source)
        elif self.chunking_strategy == "sentence":
            return self._chunk_by_sentence(text, source)
        elif self.chunking_strategy == "token":
            return self._chunk_by_token(text, source)
        elif self.chunking_strategy == "recursive":
            return self._chunk_recursive(text, source)
        else:
            return self._chunk_by_paragraph(text, source)

    def _chunk_by_paragraph(self, text: str, source: str) -> List[TextChunk]:
        """Chunk by paragraphs with optional merge."""
        paragraphs = re.split(r'\n\s*\n', text.strip())
        chunks = []
        current_chunk = []
        current_len = 0

        for para in paragraphs:
            para_len = len(para.split())
            if current_len + para_len > self.chunk_size and current_chunk:
                chunk_text = "\n\n".join(current_chunk)
                chunks.append(self._make_chunk(chunk_text, source, chunks))
                # Keep overlap
                overlap_paras = []
                overlap_len = 0
                for p in reversed(current_chunk):
                    p_len = len(p.split())
                    if overlap_len + p_len > self.chunk_overlap:
                        break
                    overlap_paras.insert(0, p)
                    overlap_len += p_len
                current_chunk = overlap_paras
                current_len = overlap_len

            current_chunk.append(para)
            current_len += para_len

        if current_chunk:
            chunk_text = "\n\n".join(current_chunk)
            chunks.append(self._make_chunk(chunk_text, source, chunks))
        return chunks

    def _chunk_by_sentence(self, text: str, source: str) -> List[TextChunk]:
        """Chunk by sentences."""
        sentences = re.split(r'(?<=[.!?])\s+', text.strip())
        chunks = []
        current_chunk = []
        current_len = 0

        for sent in sentences:
            sent_len = len(sent.split())
            if current_len + sent_len > self.chunk_size and current_chunk:
                chunk_text = " ".join(current_chunk)
                chunks.append(self._make_chunk(chunk_text, source, chunks))
                overlap_sents = []
                overlap_len = 0
                for s in reversed(current_chunk):
                    s_len = len(s.split())
                    if overlap_len + s_len > self.chunk_overlap:
                        break
                    overlap_sents.insert(0, s)
                    overlap_len += s_len
                current_chunk = overlap_sents
                current_len = overlap_len

            current_chunk.append(sent)
            current_len += sent_len

        if current_chunk:
            chunk_text = " ".join(current_chunk)
            chunks.append(self._make_chunk(chunk_text, source, chunks))
        return chunks

    def _chunk_by_token(self, text: str, source: str) -> List[TextChunk]:
        """Chunk by raw token count with overlap."""
        tokens = text.split()
        chunks = []
        for i in range(0, len(tokens), self.chunk_size - self.chunk_overlap):
            chunk_tokens = tokens[i:i + self.chunk_size]
            if len(chunk_tokens) < 10:
                continue
            chunk_text = " ".join(chunk_tokens)
            chunks.append(self._make_chunk(chunk_text, source, chunks))
        return chunks

    def _chunk_recursive(self, text: str, source: str) -> List[TextChunk]:
        """
        Recursive chunking: tries paragraph first, falls back to sentence, then token.
        """
        if len(text.split()) <= self.chunk_size:
            return [self._make_chunk(text.strip(), source, [])]

        # Try paragraph
        paras = re.split(r'\n\s*\n', text.strip())
        if len(paras) > 1:
            sub_chunks = []
            for para in paras:
                sub_chunks.extend(self._chunk_recursive(para, source))
            return sub_chunks

        # Try sentence
        sents = re.split(r'(?<=[.!?])\s+', text.strip())
        if len(sents) > 1:
            sub_chunks = []
            for sent in sents:
                sub_chunks.extend(self._chunk_recursive(sent, source))
            return sub_chunks

        # Fallback: token-level chunk
        return self._chunk_by_token(text, source)

    def _make_chunk(self, text: str, source: str, existing: List[TextChunk]) -> TextChunk:
        """Helper to create a chunk with a deterministic ID."""
        chunk_id = hashlib.md5(text.encode()).hexdigest()[:12]
        return TextChunk(
            id=chunk_id,
            text=text,
            source=source,
        )


# ============================================================================
# Embedding Function Interface
# ============================================================================

class EmbeddingFunction:
    """
    Converts text → embedding vector.
    Supports backends: mock, Ollama.
    """

    def __init__(self, backend: str = "mock", model: str = "nomic-embed-text"):
        self.backend = backend
        self.model = model
        self._client = None
        self.dimension = 768  # Default for nomic-embed-text

    async def embed(self, text: str) -> List[float]:
        """Convert text to embedding vector."""
        if self.backend == "ollama":
            return await self._ollama_embed(text)
        return self._mock_embed(text)

    async def embed_batch(self, texts: List[str]) -> List[List[float]]:
        """Embed multiple texts in batch."""
        results = []
        for text in texts:
            results.append(await self.embed(text))
        return results

    def _mock_embed(self, text: str) -> List[float]:
        """Deterministic mock embedding based on text hash."""
        h = hashlib.md5(text.encode()).hexdigest()
        seed = int(h[:8], 16)
        import random
        rng = random.Random(seed)
        vec = [rng.random() for _ in range(self.dimension)]
        # Normalize
        norm = math.sqrt(sum(v * v for v in vec))
        return [v / norm for v in vec]

    async def _ollama_embed(self, text: str) -> List[float]:
        """Embed via Ollama API."""
        import httpx
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                resp = await client.post(
                    "http://localhost:11434/api/embeddings",
                    json={"model": self.model, "prompt": text},
                )
                if resp.status_code == 200:
                    data = resp.json()
                    return data.get("embedding", self._mock_embed(text))
        except Exception as e:
            logger.warning(f"Ollama embed failed: {e}, using mock")
        return self._mock_embed(text)

    async def close(self):
        """Clean up resources."""
        pass


# ============================================================================
# Contextual Retrieval — Context Summary Generator
# ============================================================================

class ContextualRetrievalIndexer:
    """
    Contextual Retrieval: Doc + mẫu -> LLM -> viết 1 câu ngắn dán thẳng đầu mẫu.

    Giải quyết vấn đề "trượt context window":
    - Khi chunk một document dài, mỗi chunk bị mất context xung quanh
    - Giải pháp: dùng LLM tóm tắt chunk + context xung quanh thành 1 câu ngắn
    - Ghép câu đó vào đầu chunk trước khi embedding
    - Vector ngữ nghĩa + BM25 keyword cho hybrid search
    """

    def __init__(self, router=None):
        self.router = router

    async def enrich_chunk(
        self,
        chunk: TextChunk,
        doc_text: str,
        prev_text: str = "",
        next_text: str = "",
    ) -> TextChunk:
        """
        Enrich a chunk with a contextual summary.

        Doc + mẫu -> LLM -> viết 1 câu ngắn -> dán thẳng đầu mẫu -> vector ngữ nghĩa

        Args:
            chunk: The chunk to enrich
            doc_text: Full document text (for overall context)
            prev_text: Text before the chunk (previous chunk content)
            next_text: Text after the chunk (next chunk content)

        Returns:
            Enriched chunk with context_summary and full_context filled in
        """
        if self.router:
            chunk.context_summary = await self._llm_generate_context(
                chunk.text, doc_text, prev_text, next_text
            )
        else:
            chunk.context_summary = self._heuristic_context(chunk.text, prev_text)

        # Dán thẳng câu ngắn vào đầu mẫu -> vector ngữ nghĩa
        chunk.full_context = f"{chunk.context_summary}\n\n{chunk.text}"
        return chunk

    async def _llm_generate_context(
        self,
        chunk_text: str,
        doc_text: str,
        prev_text: str,
        next_text: str,
    ) -> str:
        """
        Dùng LLM để viết 1 câu ngắn mô tả chunk trong context của document.
        """
        prompt = f"""You are a context summarizer. Write ONE short sentence describing what this chunk is about in the context of the full document.

Full Document (first 2000 chars): {doc_text[:2000]}

Context before chunk: {prev_text[:500] if prev_text else '[start of document]'}

Chunk content: {chunk_text[:1000]}

Context after chunk: {next_text[:500] if next_text else '[end of chunk]'}

Write ONE short sentence (max 30 words) describing the topic and role of this chunk in the document.
Output ONLY the sentence, no prefix, no quotes."""

        try:
            result = await self.router.generate(
                prompt=prompt,
                model="qwen2.5:7b",
                system_prompt="You output only one short sentence, no extra text.",
            )
            text = result.get("text", "").strip()
            # Clean up
            text = text.strip('"').strip("'").strip()
            if text:
                return text
        except Exception as e:
            logger.warning(f"LLM context generation failed: {e}")

        return self._heuristic_context(chunk_text, prev_text)

    def _heuristic_context(self, chunk_text: str, prev_text: str) -> str:
        """Fallback heuristic when LLM unavailable."""
        # Lấy câu đầu tiên của chunk làm summary
        first_sentence = chunk_text.split('.')[0].strip()
        if len(first_sentence) > 5:
            return f"This section discusses: {first_sentence[:100]}"
        # Dùng từ đầu tiên
        first_words = ' '.join(chunk_text.split()[:10])
        return f"Content about: {first_words}"


# ============================================================================
# Q/K/V Vector Store
# ============================================================================

class QKVVectorStore:
    """
    Stores and retrieves QKV vectors.
    Implements: Token → embedding → sinh 3 vectors (Q, K, V)

    Persistence:
    - JSON snapshot on disk (VECTOR_STORE_PATH, default .data/qkv_vector_store.json)
    - Auto-load snapshot at startup, auto-save after each index_text() batch,
      on clear(), and on close() — data survives process restarts.
    """

    def __init__(
        self,
        embed_fn: Optional[EmbeddingFunction] = None,
        persist_path: Optional[str] = None,
    ):
        self.embed_fn = embed_fn or EmbeddingFunction()
        self.vectors: Dict[str, QKVVector] = {}
        self.chunks: Dict[str, TextChunk] = {}
        self.persist_path = (
            persist_path
            if persist_path is not None
            else os.getenv("VECTOR_STORE_PATH", ".data/qkv_vector_store.json")
        )
        self._load_snapshot()

    async def index_chunk(
        self,
        chunk: TextChunk,
        use_contextual: bool = False,
        contextual_indexer: Optional[ContextualRetrievalIndexer] = None,
        doc_text: str = "",
        prev_text: str = "",
        next_text: str = "",
    ) -> QKVVector:
        """
        Index a chunk: embed → split into Q/K/V subspaces.

        If use_contextual is True, the chunk text is enriched with a contextual summary
        before embedding (Contextual Retrieval technique).

        Q: query intent (what to search for)
        K: content type (what kind of info)
        V: actual content (the information itself)
        """
        # Xác định text dùng để embed
        text_to_embed = chunk.text

        if use_contextual and contextual_indexer:
            # Enrich chunk with context summary
            chunk = await contextual_indexer.enrich_chunk(
                chunk, doc_text, prev_text, next_text
            )
            # Dùng full_context (summary + text) để embed
            text_to_embed = chunk.full_context

        # Full embedding của context-text
        full_embed = await self.embed_fn.embed(text_to_embed)
        dim = len(full_embed)

        # Split into Q/K/V subspaces (3 equal parts)
        split_point = dim // 3
        q_vector = full_embed[:split_point]
        k_vector = full_embed[split_point:2 * split_point]
        v_vector = full_embed[2 * split_point:]

        # Pad if needed
        if len(q_vector) < split_point:
            q_vector.extend([0.0] * (split_point - len(q_vector)))
        if len(k_vector) < split_point:
            k_vector.extend([0.0] * (split_point - len(k_vector)))
        if len(v_vector) < split_point:
            v_vector.extend([0.0] * (split_point - len(v_vector)))

        qkv_id = f"qkv_{chunk.id}"
        qkv = QKVVector(
            id=qkv_id,
            query_vector=q_vector,
            key_vector=k_vector,
            value_vector=v_vector,
            source_chunk_id=chunk.id,
            text=chunk.text,
            context_text=text_to_embed,
            metadata=chunk.metadata,
        )

        self.vectors[qkv_id] = qkv
        self.chunks[chunk.id] = chunk
        return qkv

    async def index_text(
        self,
        text: str,
        source: str = "",
        metadata: Optional[Dict] = None,
        use_contextual: bool = False,
        contextual_indexer: Optional[ContextualRetrievalIndexer] = None,
    ) -> List[QKVVector]:
        """
        Index text: chunk, embed each chunk, store QKV.

        If use_contextual is True, applies Contextual Retrieval:
        - Each chunk is enriched with a short LLM-generated context summary
        - The summary is prepended to the chunk before embedding
        - BM25 still searches on original text

        Args:
            text: The text to index
            source: Source identifier
            metadata: Optional metadata to attach
            use_contextual: If True, enrich chunks with context summaries
            contextual_indexer: Optional pre-configured indexer
        """
        chunker = TextChunker(chunking_strategy="recursive")
        chunks = chunker.chunk(text, source)
        results = []

        if use_contextual and contextual_indexer is None:
            # Use a heuristic-only indexer (no LLM) when not provided
            contextual_indexer = ContextualRetrievalIndexer(router=None)

        # Nếu dùng contextual retrieval, cần biết context xung quanh mỗi chunk
        for i, chunk in enumerate(chunks):
            if metadata:
                chunk.metadata.update(metadata)

            if use_contextual and contextual_indexer:
                # Lấy context xung quanh
                prev_chunk = chunks[i - 1] if i > 0 else None
                next_chunk = chunks[i + 1] if i < len(chunks) - 1 else None

                qkv = await self.index_chunk(
                    chunk,
                    use_contextual=True,
                    contextual_indexer=contextual_indexer,
                    doc_text=text,
                    prev_text=prev_chunk.text if prev_chunk else "",
                    next_text=next_chunk.text if next_chunk else "",
                )
            else:
                qkv = await self.index_chunk(chunk)

            results.append(qkv)

        mode = "contextual" if use_contextual else "standard"
        logger.info(f"Indexed {len(chunks)} chunks from '{source}' (mode={mode})")
        self._save_snapshot()
        return results

    async def query(
        self,
        query_text: str,
        top_k: int = 5,
        alpha: float = 0.7,
    ) -> List[RetrievalResult]:
        """
        Query the store using Q-K attention scoring.
        - Q (query_vector) vs K (key_vector) → attention scores
        - V (value_vector) used for relevance reranking
        - alpha controls K vs V weighting
        """
        # Embed the query
        query_embed = await self.embed_fn.embed(query_text)

        if not self.vectors:
            return []

        # Split query into Q subspace
        dim = len(query_embed)
        split_point = dim // 3
        q_query = query_embed[:split_point]

        scored: List[Tuple[float, QKVVector]] = []
        for qkv in self.vectors.values():
            # Q-K attention score = cosine similarity(Q_query, K_vector)
            qk_score = self._cosine_similarity(q_query, qkv.key_vector)

            # V relevance score = cosine similarity(Q_query, V_vector)
            try:
                v_query = query_embed[2 * split_point:]
                v_score = self._cosine_similarity(v_query, qkv.value_vector)
            except Exception:
                v_score = 0.5

            combined = alpha * qk_score + (1 - alpha) * v_score
            scored.append((combined, qkv))

        # Sort by score descending
        scored.sort(key=lambda x: x[0], reverse=True)
        top = scored[:top_k]

        results = []
        for rank, (score, qkv) in enumerate(top):
            chunk = self.chunks.get(qkv.source_chunk_id)
            results.append(RetrievalResult(
                chunk_id=qkv.source_chunk_id,
                text=qkv.text[:2000],  # Truncate for LLM context
                score=round(score, 4),
                source=chunk.source if chunk else "",
                metadata=qkv.metadata,
                rank=rank + 1,
                context_summary=chunk.context_summary if chunk else "",
            ))

        return results

    async def hybrid_query(
        self,
        query_text: str,
        top_k: int = 5,
        alpha: float = 0.7,
        bm25_weight: float = 0.3,
    ) -> List[RetrievalResult]:
        """
        Hybrid search: vector Q-K scoring + BM25 keyword matching.
        - Vector search dùng context_text (đã enriched với summary)
        - BM25 search dùng original text (trước khi enriched)
        """
        # Vector results (dùng context_text đã enriched)
        vector_results = await self.query(query_text, top_k * 2, alpha)

        # BM25 keyword results (dùng original text — trước enrichment)
        bm25_results = self._bm25_search(query_text, top_k * 2)

        # Merge with weighted scoring
        merged: Dict[str, RetrievalResult] = {}

        for r in vector_results:
            r.score = r.score * (1 - bm25_weight)
            merged[r.chunk_id] = r

        for r in bm25_results:
            if r.chunk_id in merged:
                merged[r.chunk_id].score += r.score * bm25_weight
            else:
                r.score = r.score * bm25_weight
                merged[r.chunk_id] = r

        # Re-sort and take top_k
        sorted_results = sorted(merged.values(), key=lambda x: x.score, reverse=True)
        for rank, r in enumerate(sorted_results[:top_k], 1):
            r.rank = rank
            r.score = round(r.score, 4)
        return sorted_results[:top_k]

    def _bm25_search(self, query: str, top_k: int) -> List[RetrievalResult]:
        """Simple BM25-like keyword search (dùng original text)."""
        query_words = set(query.lower().split())
        k1, b = 1.5, 0.75

        all_chunks = list(self.chunks.values())
        n_chunks = len(all_chunks)
        if n_chunks == 0:
            return []

        avg_len = sum(len(c.text.split()) for c in all_chunks) / n_chunks

        # IDF for each query word
        idf: Dict[str, float] = {}
        for word in query_words:
            n_with_word = sum(1 for c in all_chunks if word in c.text.lower())
            idf[word] = math.log((n_chunks - n_with_word + 0.5) / (n_with_word + 0.5) + 1.0)

        scored = []
        for chunk in all_chunks:
            doc_len = len(chunk.text.split())
            score = 0.0
            doc_words = chunk.text.lower().split()
            word_counts = Counter(doc_words)

            for word in query_words:
                tf = word_counts.get(word, 0)
                score += idf.get(word, 0) * (tf * (k1 + 1)) / (tf + k1 * (1 - b + b * doc_len / avg_len))

            if score > 0:
                scored.append((score, chunk))

        scored.sort(key=lambda x: x[0], reverse=True)
        results = []
        for rank, (score, chunk) in enumerate(scored[:top_k], 1):
            results.append(RetrievalResult(
                chunk_id=chunk.id,
                text=chunk.text[:2000],
                score=round(score, 4),
                source=chunk.source,
                rank=rank,
                context_summary=chunk.context_summary,
            ))
        return results

    @staticmethod
    def _cosine_similarity(a: List[float], b: List[float]) -> float:
        """Compute cosine similarity between two vectors."""
        min_len = min(len(a), len(b))
        a, b = a[:min_len], b[:min_len]

        dot_product = sum(ai * bi for ai, bi in zip(a, b))
        norm_a = math.sqrt(sum(ai * ai for ai in a))
        norm_b = math.sqrt(sum(bi * bi for bi in b))

        if norm_a == 0 or norm_b == 0:
            return 0.0
        return dot_product / (norm_a * norm_b)

    def get_stats(self) -> Dict[str, Any]:
        """Return store statistics."""
        total_contextual = sum(1 for c in self.chunks.values() if c.context_summary)
        return {
            "total_chunks": len(self.chunks),
            "total_vectors": len(self.vectors),
            "dimension": self.embed_fn.dimension if hasattr(self.embed_fn, 'dimension') else 0,
            "contextual_chunks": total_contextual,
        }

    # ── Persistence ───────────────────────────────────────────

    def _serialize(self) -> Dict[str, Any]:
        return {
            "vectors": {k: asdict(v) for k, v in self.vectors.items()},
            # Drop the (unused, heavy) raw chunk embedding from the snapshot
            "chunks": {k: {**asdict(c), "embedding": None} for k, c in self.chunks.items()},
            "saved_at": time.time(),
        }

    def persist(self) -> None:
        """Public: force-save the snapshot to disk."""
        self._save_snapshot()

    def _save_snapshot(self) -> None:
        if not self.persist_path:
            return
        try:
            path = Path(self.persist_path)
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_suffix(path.suffix + ".tmp")
            tmp.write_text(json.dumps(self._serialize()))
            tmp.replace(path)
            logger.info(
                "[QKVVectorStore] Persisted %d vectors / %d chunks → %s",
                len(self.vectors), len(self.chunks), path,
            )
        except Exception as e:
            logger.warning(f"[QKVVectorStore] Persist failed: {e}")

    def _load_snapshot(self) -> None:
        if not self.persist_path:
            return
        path = Path(self.persist_path)
        if not path.exists():
            return
        try:
            data = json.loads(path.read_text())
            for k, v in (data.get("vectors") or {}).items():
                self.vectors[k] = QKVVector(**v)
            for k, c in (data.get("chunks") or {}).items():
                self.chunks[k] = TextChunk(**c)
            logger.info(
                "[QKVVectorStore] Loaded %d vectors / %d chunks from %s",
                len(self.vectors), len(self.chunks), path,
            )
        except Exception as e:
            logger.warning(f"[QKVVectorStore] Snapshot load failed (starting fresh): {e}")
            self.vectors = {}
            self.chunks = {}

    async def clear(self):
        """Clear all vectors."""
        self.vectors.clear()
        self.chunks.clear()
        self._save_snapshot()

    async def close(self):
        """Clean up (persist snapshot before shutdown)."""
        self._save_snapshot()
        await self.embed_fn.close()


# ============================================================================
# Convenience API
# ============================================================================

_default_store: Optional[QKVVectorStore] = None
_default_contextual_indexer: Optional[ContextualRetrievalIndexer] = None


def get_vector_store() -> QKVVectorStore:
    """Get singleton vector store instance."""
    global _default_store
    if _default_store is None:
        embed_fn = EmbeddingFunction(
            backend=os.getenv("EMBEDDING_BACKEND", "mock"),
            model=os.getenv("EMBEDDING_MODEL", "nomic-embed-text"),
        )
        _default_store = QKVVectorStore(embed_fn=embed_fn)
    return _default_store


def get_contextual_indexer(router=None) -> ContextualRetrievalIndexer:
    """Get singleton contextual retrieval indexer."""
    global _default_contextual_indexer
    if _default_contextual_indexer is None:
        _default_contextual_indexer = ContextualRetrievalIndexer(router=router)
    return _default_contextual_indexer