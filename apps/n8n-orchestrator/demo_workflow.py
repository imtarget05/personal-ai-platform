#!/usr/bin/env python3
"""Demo workflow execution: 1 → 2 → 3"""

import requests
import json
import time

BASE_URL = "http://127.0.0.1:8000"

def run_workflow_1(topic_data):
    """Step 1: Generate outline + draft (mock mode if no API key)"""
    # Use smaller model that works
    topic_data["ai_model"] = "openai/gpt-3.5-turbo"
    resp = requests.post(
        f"{BASE_URL}/api/workflows/01-new-topic-trigger.json/execute",
        json=topic_data,
    )
    result = resp.json()
    if "detail" in result and "Outline generation failed" in result["detail"]:
        # Mock fallback
        return {
            "status": "executed",
            "workflow": "01-new-topic-trigger.json",
            "result": {
                "status": "Draft Ready (mock)",
                "outline": f"# {topic_data['topic']}\n## Outline\n- Giới thiệu\n- Nội dung chính\n- Kết luận",
                "draft": f"# {topic_data['topic']}\n\nMock draft content...",
                "tokens_used": 0,
            },
            "timestamp": "2026-07-12T00:00:00",
        }
    return result

def run_workflow_2(topic_data):
    """Step 2: Notify editor"""
    resp = requests.post(
        f"{BASE_URL}/api/workflows/02-notify-editor.json/execute",
        json=topic_data,
    )
    return resp.json()

def run_workflow_3(topic_data):
    """Step 3: Archive to Notion"""
    resp = requests.post(
        f"{BASE_URL}/api/workflows/03-archive-to-notion.json/execute",
        json=topic_data,
    )
    return resp.json()

if __name__ == "__main__":
    # Topic mới từ pipeline
    topic = {
        "id": "DEMO-001",
        "topic": "Tương lai AI trong sáng tạo nội dung",
        "content_type": "bài blog",
        "keywords": "AI, sáng tạo, nội dung",
    }

    print("🚀 Chạy workflow tuần tự 1 → 2 → 3")
    print("=" * 50)

    # Workflow 1: Generate
    print("\n📝 Workflow 1: Generate content...")
    result_1 = run_workflow_1(topic)
    print(json.dumps(result_1, indent=2, ensure_ascii=False))

    # Workflow 2: Notify
    print("\n📧 Workflow 2: Notify editor...")
    result_2 = run_workflow_2(topic)
    print(json.dumps(result_2, indent=2, ensure_ascii=False))

    # Workflow 3: Archive
    print("\n📦 Workflow 3: Archive to Notion...")
    result_3 = run_workflow_3(topic)
    print(json.dumps(result_3, indent=2, ensure_ascii=False))

    print("\n✅ Demo hoàn thành!")