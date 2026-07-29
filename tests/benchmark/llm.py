from __future__ import annotations

import asyncio
import logging
import os
import random
import time
from typing import Any, Dict, Optional

logger = logging.getLogger(__name__)


class MockLLMRouter:
    """Mock LLM có thể fallback sang LLM thật nếu Ollama/OpenRouter có sẵn."""

    def __init__(self, prefer_real: bool = False) -> None:
        self.prefer_real = prefer_real
        self._real = None

    @property
    def real(self):
        if self._real is None and self.prefer_real:
            try:
                import sys as _sys
                _sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "apps", "ollama_bridge"))
                from llm_router import LLMRouter
                self._real = LLMRouter()
            except Exception:
                self._real = False
        return self._real

    async def generate(self, prompt: str, model: Optional[str] = None, system_prompt: Optional[str] = None) -> Dict[str, Any]:
        if self.real:
            try:
                start = time.time()
                result = await self.real.generate(prompt=prompt, model=model, system_prompt=system_prompt)
                result["latency"] = time.time() - start
                return result
            except Exception as exc:
                logger.warning("Real LLM failed, fallback mock: %s", exc)
        time.sleep(random.uniform(0.05, 0.25))
        return {"text": self._mock_reply(prompt), "model": model or "mock", "latency": random.uniform(0.05, 0.25), "cost": 0.0}

    async def close(self) -> None:
        if self.real and hasattr(self.real, "close"):
            try:
                await self.real.close()
            except Exception:
                pass

    def _mock_reply(self, prompt: str) -> str:
        lower = prompt.lower()
        if any(k in lower for k in ["email","mail"]):
            return "Subject: Scheduled Maintenance Notice\n\nDear Customer,\nWe will maintain systems on 2026-07-13 02:00-04:00 UTC. No action is required. Apologies for the inconvenience."
        if any(k in lower for k in ["marketing","campaign","facebook","linkedin","tiktok"]):
            return "# AI Marketing Campaign\n\nUSP: One brain for agents. Pain point: tool sprawl. Strategy: cross-channel. CTA: Try now."
        if any(k in lower for k in ["seo","blog"]):
            return "# AI Agent\n\nH2 Why AI Agents matter\nH3 Use cases\nFAQ..."
        if any(k in lower for k in ["video","storyboard"]):
            return "# Storyboard\n- Scene 1: Camera ... VoiceOver ... Music ... Transition ... Prompt"
        return "Benchmark simulated output for: " + prompt[:120]
