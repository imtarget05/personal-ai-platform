#!/usr/bin/env python3
"""
🚀 N8N Orchestrator Runner (Docker-free version)
Runs the 3 main workflows as a lightweight daemon with file-based triggers.
"""

import time
import json
import os
import asyncio
from pathlib import Path
from datetime import datetime

# Configuration
WORKFLOWS_DIR = Path(__file__).parent / "orchestration/n8n-workflows"
PIPELINE_FILE = Path(__file__).parent.parent / "data" / "pipeline.csv"
OPENROUTER_API_KEY = os.environ.get("OPENROUTER_API_KEY", "")
GOOGLE_SHEETS_ID = os.environ.get("GOOGLE_SHEETS_ID", "")

POLL_INTERVAL = 30  # seconds


def load_pipeline():
    """Load pipeline data from CSV (simple mock - replace with Google Sheets API)."""
    if not PIPELINE_FILE.exists():
        return []
    import csv
    with open(PIPELINE_FILE, newline="") as f:
        return list(csv.DictReader(f))


def save_pipeline(rows):
    """Save pipeline back (mock)."""
    if not PIPELINE_FILE.parent.exists():
        PIPELINE_FILE.parent.mkdir(parents=True, exist_ok=True)
    import csv
    if rows:
        with open(PIPELINE_FILE, "w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=rows[0].keys())
            writer.writeheader()
            writer.writerows(rows)


async def call_openrouter(messages, model="anthropic/claude-3.5-sonnet", max_tokens=1000):
    """Call OpenRouter API for content generation."""
    import httpx
    async with httpx.AsyncClient(timeout=120.0) as client:
        resp = await client.post(
            "https://openrouter.ai/api/v1/chat/completions",
            headers={"Authorization": f"Bearer {OPENROUTER_API_KEY}"},
            json={"model": model, "messages": messages, "max_tokens": max_tokens},
        )
        return resp.json()


def run_workflow_1_pending():
    """Workflow 01: New Topic Trigger - Generate outline + draft for Pending items."""
    if not OPENROUTER_API_KEY:
        return
    rows = load_pipeline()
    for row in rows:
        if row.get("Status") == "Pending":
            topic = row.get("Topic", "")
            content_type = row.get("Content Type", "")
            keywords = row.get("Keywords", "")

            # Generate outline
            outline_prompt = f"Viết outline chi tiết cho bài {content_type} về '{topic}'. Từ khóa: {keywords}. Format H1/H2/H3. Tiếng Việt."
            # resp = await call_openrouter([{"role": "user", "content": outline_prompt}])

            # Mock for now - in production would call API
            row["Status"] = "Draft Ready"
            row["Draft"] = f"# {topic}\n\n## Outline\n- ..."

    save_pipeline(rows)


def main():
    print("🚀 N8N Orchestrator (Docker-free mode)")
    print("=" * 50)
    print(f"📁 Workflows: {WORKFLOWS_DIR}")
    print(f"📊 Pipeline: {PIPELINE_FILE}")
    print(f"🔑 OpenRouter: {'✅' if OPENROUTER_API_KEY else '❌ (set OPENROUTER_API_KEY)'}")
    print(f"📈 Sheets ID: {'✅' if GOOGLE_SHEETS_ID else '❌ (set GOOGLE_SHEETS_ID)'}")
    print()
    print("Press Ctrl+C to stop")

    while True:
        try:
            run_workflow_1_pending()
        except Exception as e:
            print(f"❌ Workflow error: {e}")
        time.sleep(POLL_INTERVAL)


if __name__ == "__main__":
    main()