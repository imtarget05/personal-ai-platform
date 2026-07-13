#!/usr/bin/env python3
import json, os, re, requests
from pathlib import Path

N8N_BASE_URL = os.environ.get("N8N_BASE_URL", "http://127.0.0.1:5678")
N8N_API_KEY = os.environ.get(
    "N8N_API_KEY",
    "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIwNmIzMjIzMS04MjNjLTQ4MjAtOTQ2Ny1mZjQ3ZTE4M2Q2ODEiLCJpc3MiOiJuOG4iLCJhdWQiOiJwdWJsaWMtYXBpIiwianRpIjoiNmMzYjc4NWQtNWVlNi00ZjUzLTg4YzAtYTBhN2QxNTkxYTliIiwiaWF0IjoxNzgzOTMwMzczfQ.Xue5tMp2GVMUfio6BfCyKmP9De_oK3z7i1GUr-4uSOI"
)
HEADERS = {"X-N8N-API-KEY": N8N_API_KEY, "Content-Type": "application/json"}
MASTER_WF_ID = "99UkLSg9YQzCGJs0"
MAPPING_FILE = Path(__file__).parent / "master-workflow/category-mapping.json"


def fetch_workflows():
    workflows = []
    cursor = None
    while True:
        url = f"{N8N_BASE_URL}/api/v1/workflows?limit=100"
        if cursor:
            url += f"&cursor={cursor}"
        try:
            resp = requests.get(url, headers=HEADERS, timeout=30)
            if resp.status_code != 200:
                break
            data = resp.json()
            batch = data.get("data", [])
            if not batch:
                break
            workflows.extend(batch)
            cursor = data.get("nextCursor")
            if not cursor:
                break
        except Exception as e:
            print(f"Error fetching: {e}")
            break
    return workflows


def build_category_mapping(workflows):
    mapping = {}
    for wf in workflows:
        name = wf.get("name", "") or ""
        wid = wf.get("id", "")
        m = re.match(r"\[([^\]]+)\]", name)
        if m:
            cat = m.group(1)
            if cat not in mapping:
                mapping[cat] = wid
    return mapping


def update_master_workflow(mapping):
    update_url = f"{N8N_BASE_URL}/api/v1/workflows/{MASTER_WF_ID}"
    try:
        r = requests.get(update_url, headers=HEADERS, timeout=30)
        r.raise_for_status()
        master = r.json()
    except Exception as e:
        print(f"Cannot fetch master workflow: {e}")
        return

    lines = ["const categoryWorkflowMap = {"]
    for cat, wid in sorted(mapping.items()):
        lines.append(f"  '{cat}': '{wid}',")
    lines.append("};")
    js_map = "\n".join(lines)

    for node in master.get("nodes", []):
        if node.get("id") == "resolve-category":
            old_code = node["parameters"]["jsCode"]
            prefix = old_code.split("{", 1)[0] + "{\n"
            suffix = "\n\nreturn [{ json: { category, workflowId, payload, matched: !!workflowId } }];"
            node["parameters"]["jsCode"] = prefix + js_map + "\n" + suffix
            break

    payload = {
        "name": master.get("name"),
        "nodes": master.get("nodes"),
        "connections": master.get("connections"),
        "settings": master.get("settings"),
    }
    for k in ["versionId", "staticData"]:
        payload.pop(k, None)

    try:
        r = requests.post(update_url, headers=HEADERS, json=payload, timeout=60)
        if r.status_code == 200:
            print("✅ Master Trigger updated in n8n")
        else:
            print(f"❌ Update failed: {r.status_code} {r.text[:300]}")
    except Exception as e:
        print(f"❌ Update error: {e}")

    try:
        r = requests.post(
            f"{N8N_BASE_URL}/api/v1/workflows/{MASTER_WF_ID}/activate",
            headers=HEADERS,
            timeout=30,
        )
        if r.status_code == 200:
            print("✅ Master Trigger activated")
        else:
            print(f"⚠️  Activate response: {r.text[:200]}")
    except Exception as e:
        print(f"❌ Activate error: {e}")


def main():
    print("Fetching workflows from n8n...")
    workflows = fetch_workflows()
    print(f"Total workflows: {len(workflows)}")

    mapping = build_category_mapping(workflows)
    print(f"Category mappings found: {len(mapping)}")

    with open(MAPPING_FILE, "w") as f:
        json.dump(mapping, f, indent=2)
    print(f"Saved mapping to {MAPPING_FILE}")

    update_master_workflow(mapping)


if __name__ == "__main__":
    main()
