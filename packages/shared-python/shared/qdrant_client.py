"""Async Qdrant wrapper for vector search."""

import logging
from typing import Any, Dict, List, Optional

try:
    from qdrant_client import QdrantClient as _QdrantClient
    from qdrant_client.models import Distance, VectorParams, PointStruct
    QDRANT_AVAILABLE = True
except ImportError:
    QDRANT_AVAILABLE = False

from .config import get_settings

LOGGER = logging.getLogger(__name__)


class QdrantClient:
    """Async Qdrant wrapper for RAG operations."""

    def __init__(self, url: str = None, collection_name: str = "knowledge"):
        self.url = url or get_settings().qdrant_url
        self.collection_name = collection_name
        self._client: Optional[Any] = None

    async def connect(self):
        if not QDRANT_AVAILABLE:
            LOGGER.warning("Qdrant client not installed. Running in-memory fallback.")
            self._client = _InMemoryVectorStore()
            return
        self._client = _QdrantClient(url=self.url)
        # Ensure collection exists
        collections = self._client.get_collections().collections
        if not any(c.name == self.collection_name for c in collections):
            self._client.create_collection(
                collection_name=self.collection_name,
                vectors_config=VectorParams(size=384, distance=Distance.COSINE),
            )
            LOGGER.info(f"Created Qdrant collection: {self.collection_name}")

    async def disconnect(self):
        pass

    async def upsert(self, id: str, vector: List[float], payload: Dict[str, Any]):
        if self._client is None:
            await self.connect()
        if isinstance(self._client, _InMemoryVectorStore):
            await self._client.upsert(id, vector, payload)
            return
        self._client.upsert(
            collection_name=self.collection_name,
            points=[PointStruct(id=id, vector=vector, payload=payload)],
        )

    async def search(self, vector: List[float], limit: int = 5) -> List[Dict[str, Any]]:
        if self._client is None:
            await self.connect()
        if isinstance(self._client, _InMemoryVectorStore):
            return await self._client.search(vector, limit)
        results = self._client.search(
            collection_name=self.collection_name,
            query_vector=vector,
            limit=limit,
        )
        return [
            {
                "id": r.id,
                "score": r.score,
                "payload": r.payload,
            }
            for r in results
        ]

    async def delete(self, id: str):
        if self._client is None:
            await self.connect()
        if isinstance(self._client, _InMemoryVectorStore):
            await self._client.delete(id)
            return
        self._client.delete(collection_name=self.collection_name, points_selector=[id])


class _InMemoryVectorStore:
    """Fallback in-memory vector store when Qdrant is unavailable."""

    def __init__(self):
        self._vectors: Dict[str, tuple] = {}  # id -> (vector, payload)

    async def upsert(self, id: str, vector: List[float], payload: Dict[str, Any]):
        self._vectors[id] = (vector, payload)

    async def search(self, vector: List[float], limit: int = 5) -> List[Dict[str, Any]]:
        import math

        def _cosine_similarity(a, b):
            dot = sum(x * y for x, y in zip(a, b))
            norm_a = math.sqrt(sum(x * x for x in a))
            norm_b = math.sqrt(sum(x * x for x in b))
            return dot / (norm_a * norm_b) if norm_a and norm_b else 0.0

        scored = [
            (id, _cosine_similarity(vector, v), p)
            for id, (v, p) in self._vectors.items()
        ]
        scored.sort(key=lambda x: x[1], reverse=True)
        return [
            {"id": id, "score": score, "payload": payload}
            for id, score, payload in scored[:limit]
        ]

    async def delete(self, id: str):
        self._vectors.pop(id, None)


_qdrant_client: Optional[QdrantClient] = None


async def get_qdrant() -> QdrantClient:
    global _qdrant_client
    if _qdrant_client is None:
        _qdrant_client = QdrantClient()
        await _qdrant_client.connect()
    return _qdrant_client
