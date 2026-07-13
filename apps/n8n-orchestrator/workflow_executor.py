#!/usr/bin/env python3
"""
🚀 N8N Workflow Executor (Real Implementation)
Executes workflows with actual OpenRouter/AI calls.
"""

import asyncio
import json
import os
import httpx
from pathlib import Path
from typing import Dict, Any, Optional
from datetime import datetime

# Configuration from environment
OPENROUTER_API_KEY = os.environ.get("OPENROUTER_API_KEY", "")
GOOGLE_SHEETS_ID = os.environ.get("GOOGLE_SHEETS_ID", "")
GOOGLE_CREDENTIALS = os.environ.get("GOOGLE_CREDENTIALS", "")
NOTION_API_KEY = os.environ.get("NOTION_API_KEY", "")
NOTION_DATABASE_ID = os.environ.get("NOTION_DATABASE_ID", "")
SLACK_WEBHOOK = os.environ.get("SLACK_WEBHOOK_URL", "")


class WorkflowExecutor:
    """Execute n8n workflows without Docker."""

    def __init__(self):
        self.workflows_dir = Path(__file__).parent.parent.parent / "orchestration/n8n-workflows"

    async def load_workflow(self, workflow_name: str) -> Dict[str, Any]:
        """Load workflow JSON definition."""
        path = self.workflows_dir / workflow_name
        if not path.exists():
            raise FileNotFoundError(f"Workflow {workflow_name} not found")
        with open(path) as f:
            return json.load(f)

    async def call_openrouter(
        self,
        messages: list,
        model: str = "anthropic/claude-3.5-sonnet",
        max_tokens: int = 1000,
    ) -> Dict:
        """Call OpenRouter API."""
        if not OPENROUTER_API_KEY:
            return {"mock": True, "content": "Mock response - set OPENROUTER_API_KEY"}
        async with httpx.AsyncClient(timeout=120.0) as client:
            resp = await client.post(
                "https://openrouter.ai/api/v1/chat/completions",
                headers={
                    "Authorization": f"Bearer {OPENROUTER_API_KEY}",
                    "Content-Type": "application/json",
                },
                json={"model": model, "messages": messages, "max_tokens": max_tokens},
            )
            return resp.json()

    async def execute_workflow_1_pending(self, topic_data: Dict) -> Dict:
        """
        Workflow 01: Generate outline + draft for Pending topics.
        Input: { "topic": "...", "content_type": "...", "keywords": "...", "ai_model": "anthropic/claude-3.5-sonnet" }
        """
        topic = topic_data.get("topic", "")
        content_type = topic_data.get("content_type", "bài viết")
        keywords = topic_data.get("keywords", "")
        model = topic_data.get("ai_model", "anthropic/claude-3.5-sonnet")

        # Step 1: Generate outline
        outline_prompt = f"Viết outline chi tiết cho {content_type} về '{topic}'. Từ khóa: {keywords}. Format H1/H2/H3. Tiếng Việt."
        outline_resp = await self.call_openrouter(
            [{"role": "user", "content": outline_prompt}],
            model=model,
            max_tokens=1000,
        )

        if outline_resp.get("error"):
            raise Exception(f"Outline generation failed: {outline_resp.get('error')}")

        outline = outline_resp.get("choices", [{}])[0].get("message", {}).get("content", "")

        # Step 2: Generate draft
        draft_prompt = f"Dựa trên outline sau, viết {content_type} hoàn chỉnh về '{topic}'. Outline:\n{outline}\n\nViết tiếng Việt, chuẩn SEO."
        draft_resp = await self.call_openrouter(
            [{"role": "user", "content": draft_prompt}],
            model=model,
            max_tokens=3500,
        )

        draft = draft_resp.get("choices", [{}])[0].get("message", {}).get("content", "")

        return {
            "status": "Draft Ready",
            "outline": outline,
            "draft": draft,
            "tokens_used": outline_resp.get("usage", {}).get("total_tokens", 0)
            + draft_resp.get("usage", {}).get("total_tokens", 0),
        }

    async def execute_workflow_2_notify(
        self, topic_data: Dict, draft_url: str = ""
    ) -> Dict:
        """
        Workflow 02: Notify editor via email/slack.
        """
        topic = topic_data.get("topic", "")
        content_type = topic_data.get("content_type", "")
        topic_id = topic_data.get("id", "")

        # Send to Slack if webhook configured
        if SLACK_WEBHOOK:
            slack_msg = f"*📝 Content Sẵn Sàng Review!*\n\n*ID:* `{topic_id}`\n*Topic:* {topic}\n*Loại:* {content_type}\n{draft_url and f'<{draft_url}|👉 Xem bản nháp>' or ''}"
            async with httpx.AsyncClient() as client:
                await client.post(SLACK_WEBHOOK, json={"text": slack_msg})

        return {"status": "Notified", "channel": "slack" if SLACK_WEBHOOK else "mock"}

    async def execute_workflow_3_archive(self, topic_data: Dict) -> Dict:
        """
        Workflow 03: Archive to Notion.
        """
        topic = topic_data.get("topic", "")
        content_type = topic_data.get("content_type", "")
        topic_id = topic_data.get("id", "")

        if NOTION_API_KEY and NOTION_DATABASE_ID:
            # Real Notion API call
            async with httpx.AsyncClient() as client:
                await client.post(
                    "https://api.notion.com/v1/pages",
                    headers={
                        "Authorization": f"Bearer {NOTION_API_KEY}",
                        "Content-Type": "application/json",
                        "Notion-Version": "2022-06-28",
                    },
                    json={
                        "parent": {"database_id": NOTION_DATABASE_ID},
                        "properties": {
                            "Name": {"title": [{"text": {"content": topic}}]},
                            "ID": {"rich_text": [{"text": {"content": topic_id}}]},
                            "Status": {"select": {"name": "Archived"}},
                        },
                    },
                )

        return {"status": "Archived"}


# Initialize executor
executor = WorkflowExecutor()


def get_executor() -> WorkflowExecutor:
    return executor