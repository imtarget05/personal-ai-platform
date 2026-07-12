#!/usr/bin/env python3
"""
Slack Approval Agent — Personal AI Platform
============================================

Agent gửi content lên Slack để chờ approve/reject.
Kết nối với Slack webhook hoặc Slack Bolt app.
"""

import os
import logging
import httpx
from typing import Any, Dict, Optional

from agents.base import BaseAgent

logger = logging.getLogger(__name__)


class SlackApprovalAgent(BaseAgent):
    """
    Agent gửi content lên Slack channel để duyệt.
    Output: message URL hoặc status.
    """

    def __init__(self):
        super().__init__(
            name="slack_approval",
            system_prompt="""Bạn là Slack approval assistant. Format content để gửi lên Slack:
- Tiêu đề rõ ràng
- Preview ngắn gọn
- Nút Approve/Reject
- Metadata: quality score, model, latency, cost""",
            preferred_model="qwen2.5:7b",
        )

        self.webhook_url = os.getenv("SLACK_WEBHOOK_URL")
        self.bot_token = os.getenv("SLACK_BOT_TOKEN")
        self.channel = os.getenv("SLACK_APPROVAL_CHANNEL", "#content-approval")

    async def run(
        self,
        prompt: str,
        model: Optional[str] = None,
        context: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Gửi content lên Slack để duyệt.
        Context phải chứa output của agent trước (writer/social/email).
        """
        import time
        start = time.time()

        context = context or {}
        prev_output = ""

        # Lấy output từ agent trước
        for key, value in context.items():
            if isinstance(value, dict) and "output" in value:
                prev_output = value["output"]
                break

        if not prev_output:
            prev_output = prompt

        # Truncate preview
        preview = prev_output[:600] + "..." if len(prev_output) > 600 else prev_output

        # Build Slack message
        blocks = [
            {
                "type": "header",
                "text": {
                    "type": "plain_text",
                    "text": "📝 Content cần duyệt",
                    "emoji": True,
                },
            },
            {
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": f"*Preview:*\n```{preview}```",
                },
            },
            {
                "type": "actions",
                "elements": [
                    {
                        "type": "button",
                        "text": {"type": "plain_text", "text": "✅ Approve", "emoji": True},
                        "style": "primary",
                        "value": "approve",
                        "action_id": "approve_content",
                    },
                    {
                        "type": "button",
                        "text": {"type": "plain_text", "text": "❌ Reject", "emoji": True},
                        "style": "danger",
                        "value": "reject",
                        "action_id": "reject_content",
                    },
                ],
            },
        ]

        try:
            if self.webhook_url:
                success = await self._send_webhook(blocks)
            elif self.bot_token:
                success = await self._send_bot_message(blocks)
            else:
                logger.warning("No Slack credentials configured")
                success = False

            latency = time.time() - start

            return {
                "agent": self.name,
                "output": "Sent to Slack for approval" if success else "Slack not configured",
                "preview": preview,
                "latency_sec": round(latency, 2),
                "cost": 0.0,
                "model_used": "none",
                "attempts": 1,
                "evaluation": {"quality_score": 1.0 if success else 0.0},
                "success": success,
            }

        except Exception as e:
            logger.error(f"[{self.name}] Error: {e}")
            return {
                "agent": self.name,
                "output": f"Error: {e}",
                "latency_sec": round(time.time() - start, 2),
                "cost": 0.0,
                "model_used": "none",
                "attempts": 1,
                "evaluation": {"quality_score": 0.0, "status": "error"},
                "success": False,
                "error": str(e),
            }

    async def _send_webhook(self, blocks: list) -> bool:
        """Gửi qua Slack incoming webhook."""
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.post(
                    self.webhook_url,
                    json={"blocks": blocks},
                )
                return resp.status_code == 200
        except Exception as e:
            logger.error(f"Slack webhook failed: {e}")
            return False

    async def _send_bot_message(self, blocks: list) -> bool:
        """Gửi qua Slack Bot API."""
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.post(
                    "https://slack.com/api/chat.postMessage",
                    headers={"Authorization": f"Bearer {self.bot_token}"},
                    json={
                        "channel": self.channel,
                        "blocks": blocks,
                        "text": "Content cần duyệt",
                    },
                )
                data = resp.json()
                return data.get("ok", False)
        except Exception as e:
            logger.error(f"Slack bot message failed: {e}")
            return False