#!/usr/bin/env python3
"""
Import 1 best workflow from each category in workflows-source/ into n8n.
Handles:
- strip read-only fields like versionId/active/tags
- remove connections whose source node id is missing from nodes
"""

import json
import os
import sys
import requests
from pathlib import Path
from typing import Optional, Tuple

N8N_BASE_URL = os.environ.get("N8N_BASE_URL", "http://127.0.0.1:5678")
N8N_API_KEY = os.environ.get(
    "N8N_API_KEY",
    "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIwNmIzMjIzMS04MjNjLTQ4MjAtOTQ2Ny1mZjQ3ZTE4M2Q2ODEiLCJpc3MiOiJuOG4iLCJhdWQiOiJwdWJsaWMtYXBpIiwianRpIjoiNmMzYjc4NWQtNWVlNi00ZjUzLTg4YzAtYTBhN2QxNTkxYTliIiwiaWF0IjoxNzgzOTMwMzczfQ.Xue5tMp2GVMUfio6BfCyKmP9De_oK3z7i1GUr-4uSOI"
)
HEADERS = {"X-N8N-API-KEY": N8N_API_KEY, "Content-Type": "application/json"}

WORKFLOWS_SOURCE_DIR = Path("/Users/mainguyenbinhtan/Downloads/Project/personal-ai-platform/workflows-source")
STATE_FILE = Path(__file__).parent / ".import_categories_state.json"

ALLOWED_FIELDS = {"name", "nodes", "connections", "settings", "staticData", "pinData"}
ALLOWED_SETTINGS = {"executionOrder", "saveManualExecutions", "callerPolicy", "timezone", "errorWorkflow", "executionTimeout"}


def category_score(workflow: dict) -> int:
    score = 0
    nodes = workflow.get("nodes", []) or []
    name = workflow.get("name", "") or ""
    active = workflow.get("active", False)
    description = workflow.get("description", "") or ""
    if active:
        score += 50
    score += min(len(nodes), 50)
    trigger_kw = ["trigger", "webhook", "schedule", "cron", "polling", "form"]
    for node in nodes:
        nt = (node.get("type", "") or "").lower().replace("-", "")
        nn = (node.get("name", "") or "").lower().replace(" ", "")
        for kw in trigger_kw:
            if kw in nt or kw in nn:
                score += 10
                break
    connections = workflow.get("connections", {}) or {}
    if connections and len(connections) > 0:
        score += 15
    generic = ["test", "example", "demo", "sample", "template", "untitled"]
    if not any(g in name.lower() for g in generic):
        score += 10
    if description and len(description) > 20:
        score += 10
    return score


def pick_best_workflow(category_dir: Path) -> Optional[Tuple[Path, dict, int]]:
    json_files = sorted(category_dir.glob("*.json"))
    if not json_files:
        json_files = sorted(category_dir.rglob("*.json"))
    if not json_files:
        return None
    best_file, best_data, best_score = None, None, -1
    for fpath in json_files:
        try:
            with open(fpath, "r", encoding="utf-8") as f:
                data = json.load(f)
        except Exception:
            continue
        if not isinstance(data, dict):
            continue
        score = category_score(data)
        if score > best_score:
            best_score, best_file, best_data = score, fpath, data
    if best_file is None:
        return None
    return best_file, best_data, best_score


def clean_payload(payload: dict) -> dict:
    # Only keep allowed top-level fields
    cleaned = {k: v for k, v in payload.items() if k in ALLOWED_FIELDS}
    # Clean settings
    if "settings" in cleaned and isinstance(cleaned["settings"], dict):
        cleaned["settings"] = {
            sk: sv
            for sk, sv in cleaned["settings"].items()
            if sk in ALLOWED_SETTINGS and sv is not None
        }
    # Ensure minimal settings exists
    cleaned.setdefault("settings", {
        "executionOrder": "v1",
        "saveManualExecutions": True,
        "callerPolicy": "workflowsFromSameOwner",
        "timezone": "UTC",
    })
    # Fix connections referencing missing node ids
    nodes = cleaned.get("nodes", []) or []
    node_ids = {n.get("id") for n in nodes if isinstance(n, dict)}
    connections = cleaned.get("connections") or {}
    if isinstance(connections, dict):
        cleaned["connections"] = {
            key: value
            for key, value in connections.items()
            if key in node_ids
        }
    return cleaned


def get_existing_workflow_names() -> set:
    try:
        names = set()
        cursor = None
        while True:
            url = f"{N8N_BASE_URL}/api/v1/workflows?limit=100"
            if cursor:
                url += f"&cursor={cursor}"
            resp = requests.get(url, headers=HEADERS, timeout=30)
            if resp.status_code == 200:
                data = resp.json()
                for wf in data.get("data", []):
                    names.add(wf.get("name", ""))
                cursor = data.get("nextCursor")
                if not cursor:
                    break
            else:
                break
        return names
    except Exception as e:
        print(f"WARNING: {e}")
        return set()


def import_workflow(file_path: Path, category_name: str) -> dict:
    with open(file_path, "r", encoding="utf-8") as f:
        payload = json.load(f)
    original_name = payload.get("name", "Untitled") or "Untitled"
    new_name = f"[{category_name}] {original_name}"
    cleaned = clean_payload(payload)
    cleaned["name"] = new_name
    resp = requests.post(
        f"{N8N_BASE_URL}/api/v1/workflows",
        headers=HEADERS,
        json=cleaned,
        timeout=60,
    )
    if resp.status_code == 200:
        result = resp.json()
        workflow_id = result.get("id", "")
        print(f"      => Imported: {new_name} (ID: {workflow_id})")
        return {"file": file_path.name, "category": category_name, "id": workflow_id, "name": new_name, "status": "imported"}
    else:
        error = resp.text[:300]
        print(f"      => FAILED: {error}")
        return {"file": file_path.name, "category": category_name, "status": "failed", "error": error}


def load_state() -> dict:
    if STATE_FILE.exists():
        try:
            return json.loads(STATE_FILE.read_text())
        except Exception:
            pass
    return {"imported": {}, "details": []}


def save_state(state: dict):
    STATE_FILE.write_text(json.dumps(state, indent=2, ensure_ascii=False))


def main():
    print("=" * 70)
    print("  N8N WORKFLOW CATEGORY IMPORTER")
    print("=" * 70)
    try:
        resp = requests.get(f"{N8N_BASE_URL}/api/v1/workflows?limit=1", headers=HEADERS, timeout=10)
        if resp.status_code != 200:
            print(f"ERROR: Cannot connect to n8n: {resp.status_code}")
            sys.exit(1)
        print(f"Connected to n8n at {N8N_BASE_URL}")
    except Exception as e:
        print(f"ERROR: {e}")
        sys.exit(1)
    existing_names = get_existing_workflow_names()
    print(f"Found {len(existing_names)} existing workflows in n8n")
    categories = sorted([d for d in WORKFLOWS_SOURCE_DIR.iterdir() if d.is_dir() and not d.name.startswith(".")])
    print(f"Found {len(categories)} categories\n")
    state = load_state()
    imported = state.get("imported", {})
    details = state.get("details", []) or []
    results = {"success": 0, "failed": 0, "skipped": 0, "details": details}
    for idx, cat_dir in enumerate(categories, 1):
        category_name = cat_dir.name
        label = f"[{idx:3d}/{len(categories)}]"
        print(f"{label} {category_name}...", end=" ")
        if category_name in imported and imported[category_name].get("status") in ("imported", "skipped"):
            print(f"(already done)")
            results["skipped"] += 1
            continue
        best = pick_best_workflow(cat_dir)
        if best is None:
            print("NO valid workflow found")
            results["skipped"] += 1
            continue
        file_path, data, score = best
        print(f"\n       best: {file_path.name} (score={score})")
        original_name = data.get("name", "Untitled") or "Untitled"
        wf_name = f"[{category_name}] {original_name}"
        if wf_name in existing_names:
            print("       already exists, skipping")
            results["skipped"] += 1
            imported[category_name] = {"name": wf_name, "status": "skipped"}
            continue
        result = import_workflow(file_path, category_name)
        result["score"] = score
        results["details"].append(result)
        if result["status"] == "imported":
            results["success"] += 1
            imported[category_name] = result
            existing_names.add(wf_name)
        else:
            results["failed"] += 1
        if results["success"] > 0 and results["success"] % 10 == 0:
            save_state({"imported": imported, "details": results["details"]})
    save_state({"imported": imported, "details": results["details"]})
    print()
    print("=" * 70)
    print("  IMPORT SUMMARY")
    print("=" * 70)
    print(f"  Successfully imported: {results['success']}")
    print(f"  Failed:               {results['failed']}")
    print(f"  Skipped (existing):    {results['skipped']}")
    print(f"  Total categories:     {len(categories)}")
    print("=" * 70)


if __name__ == "__main__":
    main()
