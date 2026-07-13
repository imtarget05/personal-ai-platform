#!/usr/bin/env python3
"""
Bulk import all n8n workflows with batching + resume support.
"""

import json
import os
import requests
import sys
from pathlib import Path
from typing import List, Dict

N8N_BASE_URL = os.environ.get("N8N_BASE_URL", "http://127.0.0.1:5678")
N8N_API_KEY = os.environ.get("N8N_API_KEY", "")
HEADERS = {"X-N8N-API-KEY": N8N_API_KEY, "Content-Type": "application/json"} if N8N_API_KEY else {"Content-Type": "application/json"}

WORKFLOWS_DIR = Path(__file__).parent / "workflows"
STATE_FILE = Path(__file__).parent / ".import_state.json"
BATCH_SIZE = 50


def find_json_files(directory: Path) -> List[Path]:
    return sorted([p for p in directory.rglob("*.json") if p.is_file()])


def load_state() -> set:
    if STATE_FILE.exists():
        return set(json.loads(STATE_FILE.read_text()))
    return set()


def save_state(done: set):
    STATE_FILE.write_text(json.dumps(sorted(done)))


def import_workflow(file_path: Path) -> Dict:
    url = f"{N8N_BASE_URL}/api/v1/workflows"
    with open(file_path, "r", encoding="utf-8") as fp:
        payload = json.load(fp)
    resp = requests.post(url, headers=HEADERS, json=payload, timeout=60)
    resp.raise_for_status()
    data = resp.json()
    return {
        "file": file_path.name,
        "workflow_id": data.get("id") or data.get("workflowId"),
        "name": payload.get("name", ""),
    }


def main():
    files = find_json_files(WORKFLOWS_DIR)
    print(f"📄 Total workflow files: {len(files)}")
    done = load_state()
    print(f"🔄 Already imported: {len(done)}")

    success = 0
    fail = 0
    for idx, path in enumerate(files, 1):
        name = path.name
        if name in done:
            continue
        try:
            info = import_workflow(path)
            done.add(name)
            success += 1
            if success % BATCH_SIZE == 0:
                save_state(done)
                print(f"[{idx}/{len(files)}] ✅ imported {success} workflows...")
        except Exception as e:
            fail += 1
            print(f"[{idx}] ❌ failed: {name}: {e}")

    save_state(done)
    print(f"\n✅ Done: {success} imported, {fail} failed")


if __name__ == "__main__":
    main()
