#!/usr/bin/env python3
"""
Import Telegram workflows into n8n.
Tận dụng import_to_n8n.py pattern.
"""

import json
import os
import sys
import requests
from pathlib import Path

N8N_BASE_URL = os.environ.get("N8N_BASE_URL", "http://127.0.0.1:5678")
N8N_API_KEY = os.environ.get("N8N_API_KEY", "")
N8N_USER = os.environ.get("N8N_USER", "admin")
N8N_PASSWORD = os.environ.get("N8N_PASSWORD", "admin")

HEADERS = {"Content-Type": "application/json"}
AUTH = None

if N8N_API_KEY:
    HEADERS["X-N8N-API-KEY"] = N8N_API_KEY
else:
    AUTH = (N8N_USER, N8N_PASSWORD)

TELEGRAM_DIR = Path(__file__).parent / "templates" / "telegram"


def import_workflow(file_path: Path) -> dict:
    """Import 1 workflow JSON vào n8n."""
    url = f"{N8N_BASE_URL}/api/v1/workflows"
    with open(file_path, "r", encoding="utf-8") as f:
        payload = json.load(f)

    resp = requests.post(url, headers=HEADERS, auth=AUTH, json=payload, timeout=60)
    resp.raise_for_status()
    data = resp.json()

    return {
        "file": file_path.name,
        "workflow_id": data.get("id") or data.get("workflowId"),
        "name": payload.get("name", ""),
    }


def activate_workflow(workflow_id: str):
    """Kích hoạt workflow."""
    url = f"{N8N_BASE_URL}/api/v1/workflows/{workflow_id}/activate"
    resp = requests.post(url, headers=HEADERS, auth=AUTH, timeout=30)
    if resp.status_code == 200:
        print(f"  ✅ Activated: {workflow_id}")
    else:
        print(f"  ⚠️  Activation returned {resp.status_code}: {resp.text}")


def main():
    if not TELEGRAM_DIR.exists():
        print(f"❌ Telegram templates directory not found: {TELEGRAM_DIR}")
        sys.exit(1)

    files = sorted(TELEGRAM_DIR.glob("*.json"))
    if not files:
        print(f"❌ No JSON files found in {TELEGRAM_DIR}")
        sys.exit(1)

    print(f"📄 Found {len(files)} Telegram workflow(s):")
    for f in files:
        print(f"  - {f.name}")

    print(f"\n🔌 Connecting to n8n at: {N8N_BASE_URL}")
    print(f"{'='*60}\n")

    success = 0
    fail = 0
    for path in files:
        try:
            info = import_workflow(path)
            success += 1
            print(f"✅ Imported: {info['file']} → ID: {info['workflow_id']}")

            activate_workflow(info["workflow_id"])

        except Exception as e:
            fail += 1
            print(f"❌ Failed: {path.name}: {e}")

    print(f"\n{'='*60}")
    print(f"📊 Result: {success} imported, {fail} failed")
    print(f"\n📋 Các bước tiếp theo:")
    print(f"   1. Vào n8n UI ({N8N_BASE_URL}) để kiểm tra workflow")
    print(f"   2. Cấu hình Telegram Bot credentials (nếu chưa có)")
    print(f"   3. Set webhook URL (dùng ngrok nếu local)")
    print(f"   4. Test: gửi tin nhắn đến Telegram Bot")


if __name__ == "__main__":
    main()
