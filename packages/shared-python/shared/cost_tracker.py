"""Real cost tracking for LLM usage across the Personal AI Platform.

Single source of truth for:
- Model pricing (USD per 1K tokens) — updated 2025
- Cost computation per LLM call
- Accumulated totals (per model / per provider)
- JSON persistence so cost data survives restarts

Usage:
    from shared.cost_tracker import get_cost_tracker

    tracker = get_cost_tracker()
    tracker.record(model="gpt-4o", provider="openai",
                   input_tokens=1200, output_tokens=300)
    print(tracker.summary()["total_cost_usd"])
"""

from __future__ import annotations

import json
import logging
import os
import threading
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

LOGGER = logging.getLogger(__name__)

# ═══════════════════════════════════════════════════════════════
# Real model pricing — USD per 1K tokens (2025)
# ═══════════════════════════════════════════════════════════════

MODEL_PRICING: Dict[str, Dict[str, float]] = {
    # ── OpenAI ─────────────────────────────────────────────────
    "gpt-4o": {"input": 0.0025, "output": 0.01},
    "gpt-4o-mini": {"input": 0.00015, "output": 0.0006},
    "gpt-4-turbo": {"input": 0.01, "output": 0.03},
    "o1": {"input": 0.015, "output": 0.06},
    "o3-mini": {"input": 0.0011, "output": 0.0044},
    # ── Anthropic ──────────────────────────────────────────────
    "claude-3-5-sonnet": {"input": 0.003, "output": 0.015},
    "claude-3-5-sonnet-20241022": {"input": 0.003, "output": 0.015},
    "claude-3-5-haiku": {"input": 0.0008, "output": 0.004},
    "claude-3-5-haiku-20241022": {"input": 0.0008, "output": 0.004},
    "claude-3-opus": {"input": 0.015, "output": 0.075},
    "claude-3-haiku": {"input": 0.00025, "output": 0.00125},
    # ── OpenRouter (approximate — varies by provider) ─────────
    "qwen/qwen-2.5-72b-instruct": {"input": 0.00035, "output": 0.0004},
    "deepseek/deepseek-r1": {"input": 0.00055, "output": 0.00219},
    "meta-llama/llama-3.3-70b-instruct": {"input": 0.00035, "output": 0.0004},
    "openrouter/auto": {"input": 0.001, "output": 0.003},
    # ── Local models — zero marginal cost ─────────────────────
    "ollama": {"input": 0.0, "output": 0.0},
    "vllm": {"input": 0.0, "output": 0.0},
    "local": {"input": 0.0, "output": 0.0},
    "huggingface-local": {"input": 0.0, "output": 0.0},
    "mock": {"input": 0.0, "output": 0.0},
}

# Provider-level fallback pricing when exact model is unknown
PROVIDER_DEFAULT_PRICING: Dict[str, Dict[str, float]] = {
    "openai": {"input": 0.0025, "output": 0.01},
    "anthropic": {"input": 0.003, "output": 0.015},
    "openrouter": {"input": 0.001, "output": 0.003},
    "groq": {"input": 0.0001, "output": 0.0002},
    "huggingface": {"input": 0.0, "output": 0.0},
    "ollama": {"input": 0.0, "output": 0.0},
    "vllm": {"input": 0.0, "output": 0.0},
    "local": {"input": 0.0, "output": 0.0},
}

DEFAULT_PERSIST_PATH = os.getenv("COST_TRACKING_PATH", ".data/llm_costs.json")
MAX_STORED_RECORDS = 500


def estimate_tokens(text: str) -> int:
    """Rough token estimate (~4 chars/token) when provider returns no usage."""
    return max(1, len(text) // 4) if text else 0


class CostTracker:
    """Accumulates real LLM cost with JSON persistence."""

    def __init__(self, persist_path: Optional[str] = None):
        self.persist_path = persist_path if persist_path is not None else DEFAULT_PERSIST_PATH
        self._lock = threading.Lock()
        self._records: List[Dict[str, Any]] = []
        self._since: float = time.time()
        self._totals: Dict[str, Any] = self._empty_totals()
        self._load()

    # ── Pricing ───────────────────────────────────────────────

    @staticmethod
    def pricing_for(model: str, provider: str = "") -> Dict[str, float]:
        """Look up pricing for a model (exact → prefix → provider default → free)."""
        if model in MODEL_PRICING:
            return MODEL_PRICING[model]
        # Prefix / contains match (e.g. "claude-3-5-sonnet-20241022" vs "claude-3-5-sonnet")
        model_lower = (model or "").lower()
        for name, pricing in MODEL_PRICING.items():
            if model_lower and (model_lower in name.lower() or name.lower() in model_lower):
                return pricing
        return PROVIDER_DEFAULT_PRICING.get(provider, {"input": 0.0, "output": 0.0})

    @classmethod
    def compute_cost(cls, model: str, provider: str, input_tokens: int, output_tokens: int) -> float:
        pricing = cls.pricing_for(model, provider)
        return (input_tokens / 1000.0) * pricing["input"] + (output_tokens / 1000.0) * pricing["output"]

    # ── Recording ─────────────────────────────────────────────

    def record(
        self,
        model: str,
        provider: str,
        input_tokens: int = 0,
        output_tokens: int = 0,
        cost_usd: Optional[float] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Record one LLM call. If cost_usd is None, compute from pricing table."""
        if cost_usd is None:
            cost_usd = self.compute_cost(model, provider, input_tokens, output_tokens)

        entry = {
            "ts": time.time(),
            "model": model,
            "provider": provider,
            "input_tokens": int(input_tokens),
            "output_tokens": int(output_tokens),
            "cost_usd": round(float(cost_usd), 8),
            "metadata": metadata or {},
        }

        with self._lock:
            self._records.append(entry)
            if len(self._records) > MAX_STORED_RECORDS:
                self._records = self._records[-MAX_STORED_RECORDS:]
            self._accumulate(entry)
            self._save()
        return entry

    def _accumulate(self, entry: Dict[str, Any]) -> None:
        t = self._totals
        t["total_cost_usd"] += entry["cost_usd"]
        t["total_calls"] += 1
        t["total_input_tokens"] += entry["input_tokens"]
        t["total_output_tokens"] += entry["output_tokens"]

        for bucket, key in (("by_model", entry["model"]), ("by_provider", entry["provider"])):
            group = t[bucket].setdefault(key, {
                "cost_usd": 0.0, "calls": 0, "input_tokens": 0, "output_tokens": 0,
            })
            group["cost_usd"] += entry["cost_usd"]
            group["calls"] += 1
            group["input_tokens"] += entry["input_tokens"]
            group["output_tokens"] += entry["output_tokens"]

    # ── Summary / reset ───────────────────────────────────────

    def summary(self, recent: int = 20) -> Dict[str, Any]:
        with self._lock:
            totals = json.loads(json.dumps(self._totals))  # deep copy
            totals["total_cost_usd"] = round(totals["total_cost_usd"], 6)
            for bucket in ("by_model", "by_provider"):
                for group in totals[bucket].values():
                    group["cost_usd"] = round(group["cost_usd"], 6)
            return {
                **totals,
                "since": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(self._since)),
                "pricing_table": MODEL_PRICING,
                "recent_calls": list(self._records[-recent:]),
            }

    def reset(self) -> None:
        with self._lock:
            self._records = []
            self._totals = self._empty_totals()
            self._since = time.time()
            self._save()

    # ── Persistence ───────────────────────────────────────────

    @staticmethod
    def _empty_totals() -> Dict[str, Any]:
        return {
            "total_cost_usd": 0.0,
            "total_calls": 0,
            "total_input_tokens": 0,
            "total_output_tokens": 0,
            "by_model": {},
            "by_provider": {},
        }

    def _save(self) -> None:
        if not self.persist_path:
            return
        try:
            path = Path(self.persist_path)
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_suffix(path.suffix + ".tmp")
            tmp.write_text(json.dumps({
                "since": self._since,
                "totals": self._totals,
                "records": self._records,
            }))
            tmp.replace(path)
        except Exception as e:  # never break the caller on persist errors
            LOGGER.warning("[CostTracker] Persist failed: %s", e)

    def _load(self) -> None:
        if not self.persist_path:
            return
        path = Path(self.persist_path)
        if not path.exists():
            return
        try:
            data = json.loads(path.read_text())
            self._since = float(data.get("since", time.time()))
            totals = data.get("totals") or {}
            empty = self._empty_totals()
            empty.update({k: v for k, v in totals.items() if k in empty})
            self._totals = empty
            self._records = list(data.get("records", []))[-MAX_STORED_RECORDS:]
            LOGGER.info(
                "[CostTracker] Loaded %d records, total $%.4f from %s",
                len(self._records), self._totals["total_cost_usd"], path,
            )
        except Exception as e:
            LOGGER.warning("[CostTracker] Load failed (starting fresh): %s", e)
            self._totals = self._empty_totals()
            self._records = []


_tracker: Optional[CostTracker] = None
_tracker_lock = threading.Lock()


def get_cost_tracker() -> CostTracker:
    """Process-wide singleton cost tracker (persisted to COST_TRACKING_PATH)."""
    global _tracker
    if _tracker is None:
        with _tracker_lock:
            if _tracker is None:
                _tracker = CostTracker()
    return _tracker
