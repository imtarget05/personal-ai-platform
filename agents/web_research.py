from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from typing import Any, Dict, List, Optional

from agents.root_agent import EvidenceItem

logger = logging.getLogger(__name__)


@dataclass
class WebSearchResult:
    text: str
    url: str
    title: str
    source_type: str = "web"
    score: float = 0.7


class InternetSearchTool:
    """
    Internet search wrapper with Tavily + graceful fallback.
    Returns List[EvidenceItem] to plug into RAG / synthesis pipelines.
    """

    def __init__(
        self,
        *,
        tavily_api_key: Optional[str] = None,
        tavily_base_url: Optional[str] = None,
        http_get_timeout: float = 8.0,
    ) -> None:
        self.tavily_api_key = tavily_api_key
        self.tavily_base_url = tavily_base_url or "https://api.tavily.com/search"
        self.http_get_timeout = http_get_timeout

    async def search(
        self, query: str, max_results: int = 5
    ) -> List[EvidenceItem]:
        results: List[Dict[str, Any]] = []
        if self.tavily_api_key:
            results = await self._tavily_search(query, max_results)

        evidence: List[EvidenceItem] = []
        for res in results:
            evidence.append(EvidenceItem(
                content=res.get("text", ""),
                source=res.get("url", ""),
                relevance_score=float(res.get("score", 0.7)),
                query_used=query,
                metadata={
                    "title": res.get("title", ""),
                    "source_type": res.get("source_type", "web"),
                },
            ))
        return evidence

    async def _tavily_search(self, query: str, max_results: int) -> List[Dict[str, Any]]:
        body = {
            "api_key": self.tavily_api_key,
            "query": query,
            "search_depth": "basic",
            "max_results": max_results,
        }

        try:
            import httpx
            async with httpx.AsyncClient(timeout=self.http_get_timeout) as client:
                resp = await client.post(self.tavily_base_url, json=body)
                resp.raise_for_status()
                data = resp.json()
                out: List[Dict[str, Any]] = []
                for item in data.get("results", [])[:max_results]:
                    out.append({
                        "text": item.get("content", ""),
                        "url": item.get("url", ""),
                        "title": item.get("title", ""),
                        "source_type": "web",
                        "score": item.get("score", 0.7),
                    })
                return out
        except Exception as exc:
            logger.warning("Tavily search failed: %s", exc)
            return []

    async def close(self):
        return None
