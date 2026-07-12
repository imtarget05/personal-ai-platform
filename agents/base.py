#!/usr/bin/env python3
"""
Base Agent — Personal AI Platform
Tất cả 22+ specialized agents kế thừa từ class này.

Pipeline: run() → evaluate() → improve() nếu score thấp → notify Slack
"""

import asyncio
import logging
import os
import time
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)


class BaseAgent:
    """
    Base class cho tất cả agents.
    
    Pipeline chuẩn:
    1. run()         — Thực thi task với LLM
    2. evaluate()    — Chấm điểm output (quality_score 0-1)
    3. improve()     — Nếu score < threshold, thử lại với prompt tốt hơn
    4. notify()      — Gửi kết quả lên Slack chờ approve
    """

    QUALITY_THRESHOLD = 0.7
    MAX_RETRIES = 2

    def __init__(
        self,
        name: str,
        system_prompt: str,
        preferred_model: Optional[str] = None,
        quality_threshold: float = 0.7
    ):
        self.name = name
        self.system_prompt = system_prompt
        self.preferred_model = preferred_model
        self.quality_threshold = quality_threshold
        self.latency_history: List[float] = []
        self.cost_history: List[float] = []
        self._router = None

    @property
    def router(self):
        """Lazy-load LLM router."""
        if self._router is None:
            import sys, os
            # The canonical router directory uses a hyphen.  A legacy
            # apps/ollama_bridge copy also exists, but it lacks OpenRouter and
            # caused local runs to behave differently from Docker.
            sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'apps', 'ollama-bridge'))
            try:
                from llm_router import LLMRouter
                self._router = LLMRouter()
            except ImportError:
                # Fallback: mock router for testing
                self._router = _MockRouter()
        return self._router

    async def run(
        self,
        prompt: str,
        model: Optional[str] = None,
        context: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Thực thi task. Pipeline: LLM → evaluate → improve nếu cần.
        """
        start = time.time()
        model = model or self.preferred_model

        attempt = 0
        last_result = None
        last_eval = None

        while attempt <= self.MAX_RETRIES:
            try:
                # Step 1: Generate
                result = await self.router.generate(
                    prompt=prompt,
                    model=model,
                    system_prompt=self.system_prompt,
                )
                text = result.get("text", "")

                # Step 2: Evaluate
                evaluation = self.evaluate(text, context)
                score = evaluation.get("quality_score", 0.5)

                last_result = result
                last_eval = evaluation

                if score >= self.quality_threshold:
                    break  # Quality is good

                # Step 3: Improve prompt nếu score thấp
                if attempt < self.MAX_RETRIES:
                    logger.info(
                        f"[{self.name}] Score {score:.2f} < {self.quality_threshold}. "
                        f"Improving (attempt {attempt+1}/{self.MAX_RETRIES})..."
                    )
                    prompt = self._improve_prompt(prompt, text, evaluation)

                attempt += 1

            except Exception as e:
                logger.error(f"[{self.name}] Error on attempt {attempt}: {e}")
                last_result = {"text": "", "error": str(e), "model": model or "unknown"}
                last_eval = {"quality_score": 0.0, "status": "error"}
                attempt += 1

        latency = time.time() - start
        self.latency_history.append(latency)
        self.cost_history.append(last_result.get("cost", 0.0) if last_result else 0.0)

        return {
            "agent": self.name,
            "output": last_result.get("text", "") if last_result else "",
            "latency_sec": round(latency, 2),
            "cost": last_result.get("cost", 0.0) if last_result else 0.0,
            "model_used": last_result.get("model", "") if last_result else "",
            "attempts": attempt,
            "evaluation": last_eval or {},
            "success": bool(last_result and not last_result.get("error")),
        }

    def evaluate(
        self,
        output: str,
        context: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Đánh giá chất lượng output.
        Subclasses override với tiêu chí cụ thể.
        """
        if not output or len(output.strip()) < 10:
            return {"quality_score": 0.0, "status": "empty", "reason": "Empty output"}

        words = output.split()
        word_count = len(words)

        # Scoring logic cơ bản
        score = 0.5
        if word_count >= 50:
            score += 0.1
        if word_count >= 200:
            score += 0.1
        if "error" in output.lower() or "failed" in output.lower():
            score -= 0.2
        if word_count >= 500:
            score += 0.1

        score = max(0.0, min(1.0, score))

        return {
            "quality_score": score,
            "word_count": word_count,
            "status": "passed" if score >= self.quality_threshold else "failed",
            "reason": f"word_count={word_count}, score={score:.2f}",
        }

    def _improve_prompt(
        self,
        original_prompt: str,
        failed_output: str,
        evaluation: Dict[str, Any]
    ) -> str:
        """
        Tạo improved prompt dựa trên output không đạt.
        """
        reason = evaluation.get("reason", "")
        return (
            f"{original_prompt}\n\n"
            f"[Yêu cầu bổ sung] Output trước đây chưa đạt yêu cầu ({reason}). "
            f"Hãy viết chi tiết hơn, đầy đủ hơn, đảm bảo chất lượng cao."
        )

    async def notify_slack(
        self,
        result: Dict[str, Any],
        webhook_url: Optional[str] = None
    ) -> bool:
        """
        Gửi kết quả lên Slack để duyệt đăng bài.
        Returns True nếu gửi thành công.
        """
        webhook_url = webhook_url or os.getenv("SLACK_WEBHOOK_URL")
        if not webhook_url:
            logger.warning(f"[{self.name}] No SLACK_WEBHOOK_URL set, skipping notify")
            return False

        import httpx
        score = result.get("evaluation", {}).get("quality_score", 0.0)
        emoji = "✅" if score >= self.quality_threshold else "⚠️"

        payload = {
            "blocks": [
                {
                    "type": "header",
                    "text": {"type": "plain_text", "text": f"{emoji} {self.name} — Content Ready"}
                },
                {
                    "type": "section",
                    "text": {
                        "type": "mrkdwn",
                        "text": (
                            f"*Quality Score:* {score:.0%}\n"
                            f"*Model:* {result.get('model_used', '')}\n"
                            f"*Latency:* {result.get('latency_sec', 0):.1f}s\n"
                            f"*Cost:* ${result.get('cost', 0.0):.4f}\n\n"
                            f"*Output Preview:*\n```{result.get('output', '')[:400]}```"
                        )
                    }
                },
                {
                    "type": "actions",
                    "elements": [
                        {
                            "type": "button",
                            "text": {"type": "plain_text", "text": "✅ Approve & Post"},
                            "style": "primary",
                            "value": "approve"
                        },
                        {
                            "type": "button",
                            "text": {"type": "plain_text", "text": "❌ Reject"},
                            "style": "danger",
                            "value": "reject"
                        }
                    ]
                }
            ]
        }

        try:
            async with httpx.AsyncClient() as client:
                resp = await client.post(webhook_url, json=payload, timeout=10.0)
                return resp.status_code == 200
        except Exception as e:
            logger.error(f"[{self.name}] Slack notify failed: {e}")
            return False

    def get_stats(self) -> Dict[str, Any]:
        """Return agent performance stats."""
        return {
            "agent": self.name,
            "total_runs": len(self.latency_history),
            "avg_latency_sec": sum(self.latency_history) / len(self.latency_history) if self.latency_history else 0,
            "total_cost": sum(self.cost_history),
        }

    async def close(self):
        if self._router:
            await self._router.close()


class _MockRouter:
    """Mock router for testing without Ollama."""
    async def generate(self, prompt: str, **kwargs):
        return {"text": f"[MOCK] Response to: {prompt[:50]}...", "model": "mock", "cost": 0.0}
    async def close(self):
        pass
