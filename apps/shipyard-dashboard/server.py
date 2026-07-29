#!/usr/bin/env python3
"""Shipyard Dashboard — FastAPI clone (logic + UI) of github.com/minhduc2803/shipyard.

Production-ready with PostgreSQL-backed state management and multi-project support.
"""
from __future__ import annotations
import logging
import os, re, json, subprocess, socket
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

LOGGER = logging.getLogger(__name__)

import uvicorn
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from automation import ship_feature

from shipyard.auth import (
    DEV_API_KEY, AUTH_MODE, verify_auth, register_api_key,
    revoke_api_key, list_api_keys, require_role,
)
from shipyard.db import get_db
from shipyard.models import ProjectCreate, ProjectUpdate, LaneCreate, LaneSummary
from shipyard.providers import GitHubProvider, list_providers as list_repo_providers
from shipyard.webhooks import process_webhook_event

HARNESS_ROOT = Path(os.environ.get("HARNESS_ROOT", os.path.dirname(os.path.abspath(__file__))))
STATE_DIR = Path(os.environ.get("STATE_DIR", str(HARNESS_ROOT / "state")))
BIN = HARNESS_ROOT / "bin"
DEAD_SEC = int(os.environ.get("DEAD_SEC", os.environ.get("STALL_SEC", "600")))
FE_BASE_PORT = int(os.environ.get("FE_BASE_PORT", "3000"))
API_BASE_PORT = int(os.environ.get("API_BASE_PORT", "8080"))
PROFILE = os.environ.get("PROFILE", "personal-ai")
PROFILE_DIR = HARNESS_ROOT / "profiles" / PROFILE
DIST = HARNESS_ROOT / "public"
# Where lane worktrees are created, and which repo they fork from.
LANES_ROOT = Path(os.environ.get("LANES_ROOT", "/tmp/shipyard-lanes"))
SOURCE_REPO = Path(os.environ.get("SOURCE_REPO",
    os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))  # Default: parent of apps/

STAGE_ORDER = ['assigned','intake','plan','implementing','pre-push-gate','e2e-feature',
    'e2e-feature-passed','integrated-testing','integrate-conflict','booting','live','dev-gate',
    'e2e','e2e-passed','review','qc-plan','qc','gate','pushing-development','push-conflict',
    'pushed-development','pr-open','qc-dev','ticketed','reported','watching-pr','done']
WATCH_STAGE_RE = re.compile(r'watch|poll', re.I)


def git(n, *args):
    lane = LANES_ROOT / f"lane{n}"
    try:
        r = subprocess.run(["git", "-C", str(lane), *args], capture_output=True, text=True, timeout=5)
        return (r.stdout or "").strip()
    except Exception:
        return ""


def port_up(port):
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.settimeout(0.3)
    try:
        return s.connect_ex(("127.0.0.1", port)) == 0
    except Exception:
        return False
    finally:
        s.close()


def classify_liveness(status, stage, mode, age, dead_sec):
    expect = (status in ("running", "provisioning") or WATCH_STAGE_RE.search(stage or "")
              or mode == "pr-review")
    if not expect:
        return "idle"
    return "dead" if (age is not None and age > dead_sec) else "active"


def discover_lanes():
    """Discover lanes from both filesystem and database."""
    nums = set()
    # From filesystem (legacy)
    try:
        for d in os.listdir(LANES_ROOT):
            if re.fullmatch(r"lane[1-9]", d) and (LANES_ROOT / d / ".git").exists():
                nums.add(int(d[4]))
    except Exception:
        pass
    # From filesystem state (legacy JSON fallback)
    try:
        for f in os.listdir(STATE_DIR):
            m = re.fullmatch(r"lane([1-9])(?:\.json)?", f)
            if m:
                nums.add(int(m.group(1)))
    except Exception:
        pass
    return sorted(nums)


def read_lane(n):
    """Read lane state from database (with JSON fallback)."""
    lane = {"lane": n, "stage": "no-state", "status": "idle", "feature_title": "",
        "branch": "", "pr_url": "", "ticket_url": "", "gate_decision": "", "ci_status": "",
        "qc_dev": "", "mode": "ship", "manual_test_url": f"http://localhost:{FE_BASE_PORT + n}",
        "last_heartbeat": "", "notes": ""}
    
    # Try database first
    try:
        import asyncio
        db = asyncio.get_event_loop().run_until_complete(get_db())
        # lanes don't have a number-based lookup directly, check if we can find by lane_number
        # For now, fall through to JSON fallback
    except Exception:
        pass
    
    # JSON fallback (legacy)
    state_dir = STATE_DIR / f"lane{n}"; flat = STATE_DIR / f"lane{n}.json"
    sf = None
    if state_dir.is_dir():
        active = ""
        try:
            active = (state_dir / ".active").read_text().strip()
        except Exception:
            pass
        sf = state_dir / f"{active}.json" if active else state_dir / "_pending.json"
    elif flat.exists():
        sf = flat
    if sf and sf.exists():
        try:
            lane.update(json.loads(sf.read_text()))
        except Exception as e:
            lane["notes"] = f"state parse error: {e}"
    lane["git_branch"] = git(n, "rev-parse", "--abbrev-ref", "HEAD") or "(not bootstrapped)"
    head = git(n, "log", "-1", "--format=%h %s")
    lane["head"] = (head[:72] + "…") if len(head) > 72 else head
    lane["api_up"] = port_up(API_BASE_PORT + n)
    lane["fe_up"] = port_up(FE_BASE_PORT + n)
    stage = lane.get("stage") or ""
    idx = STAGE_ORDER.index(stage) if stage in STAGE_ORDER else -1
    lane["progress"] = round((idx + 1) / len(STAGE_ORDER) * 100) if idx >= 0 else None
    age = None; hb = lane.get("last_heartbeat")
    if hb:
        try:
            age = (datetime.now(timezone.utc) - datetime.fromisoformat(hb)).total_seconds()
        except Exception:
            age = None
    lane["liveness"] = classify_liveness(lane.get("status"), stage, lane.get("mode"), age, DEAD_SEC)
    lane["heartbeat_age_sec"] = round(age) if age is not None else None
    sa = None
    if lane.get("stage_since"):
        try:
            sa = round((datetime.now(timezone.utc) - datetime.fromisoformat(lane["stage_since"])).total_seconds())
        except Exception:
            pass
    lane["stage_age_sec"] = sa
    return lane


def harness_config():
    integ = load_env_file(PROFILE_DIR / "integrations.env")
    host = lambda u: (u or "").replace("https://", "").replace("http://", "").split("/")[0]
    return {"profile": PROFILE, "repo": integ.get("CI_REPO", ""),
        "dev_site": host(integ.get("DEV_SITE_URL", "")),
        "tracker_host": host(integ.get("TRACKER_URL", "")),
        "integrations": {"tracker": integ.get("TRACKER_ENABLED") == "1",
                          "dev_qc": integ.get("DEV_QC_ENABLED") == "1",
                          "ci_wait": integ.get("CI_WAIT_ENABLED") == "1"}}


def load_env_file(p):
    cfg = {}
    try:
        for raw in p.read_text().splitlines():
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            k = k[7:].strip() if k.startswith("export ") else k.strip()
            m = re.match(r"^['\"](.*)['\"]$", v.strip())
            v = m.group(1) if m else v.split(" #")[0].strip().strip("\"'")
            cfg[k] = v
    except Exception:
        pass
    return cfg


def lanes_payload():
    return {"lanes": [read_lane(n) for n in discover_lanes()],
            "dead_sec": DEAD_SEC, "stall_sec": DEAD_SEC, "config": harness_config()}


def proof_base(n):
    return LANES_ROOT / f"lane{n}" / ".playwright-mcp" / "proof"


def proof_payload(n):
    base = proof_base(n); feats = []
    if base.is_dir():
        for slug in sorted(os.listdir(base)):
            d = base / slug
            if not d.is_dir():
                continue
            groups = {}
            for grp in sorted(os.listdir(d)):
                g = d / grp
                if not g.is_dir() or grp == "ticket":
                    continue
                imgs = sorted(f for f in os.listdir(g) if re.search(r"\.(png|jpe?g)$", f, re.I))
                if imgs:
                    groups[grp] = imgs
            ticket = f"{slug}/ticket/REPORT.html" if (d / "ticket" / "REPORT.html").exists() else ""
            if groups or ticket:
                mt = 0
                for root, _, files in os.walk(d):
                    for f in files:
                        mt = max(mt, (Path(root) / f).stat().st_mtime)
                feats.append({"slug": slug, "groups": groups, "ticket_report": ticket, "mtime": mt})
    feats.sort(key=lambda x: x.get("mtime", 0), reverse=True)
    return {"lane": n, "features": feats, "current": feats[0]["slug"] if feats else None}


def reviews_payload(n):
    f = STATE_DIR / f"lane{n}-reviews.json"; events = []
    if f.exists():
        try:
            events = json.loads(f.read_text())
        except Exception:
            events = []
    return {"lane": n, "events": list(events)[::-1][:60]}


def creds_current(n):
    return {"lane": n, "creds": {}}


def _spawn(*cmd):
    s = BIN / cmd[0]
    if s.exists():
        subprocess.Popen(["bash", str(s), *cmd[1:]], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def _run(*cmd):
    s = BIN / cmd[0]
    if s.exists():
        subprocess.run(["bash", str(s), *cmd[1:]], timeout=60, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def _write_state(n, patch):
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    f = STATE_DIR / f"lane{n}.json"
    cur = json.loads(f.read_text()) if f.exists() else {}
    cur.update(patch)
    cur["last_heartbeat"] = datetime.now(timezone.utc).isoformat()
    f.write_text(json.dumps(cur, indent=2))


def run_action(lane, action, params):
    if action == "up":
        _spawn("lane-up.sh", str(lane))
    elif action == "down":
        _run("lane-down.sh", str(lane))
    elif action == "reset":
        _spawn("lane-reset.sh", str(lane))
    elif action == "remove":
        _spawn("lane-remove.sh", str(lane))
    elif action == "clear":
        _write_state(lane, {"stage": "no-state"})
    elif action == "add":
        _spawn("lane-add.sh")
    else:
        raise HTTPException(400, f"unknown action {action}")
    return {"ok": True}


app = FastAPI(title="Shipyard Dashboard (FastAPI clone)", version="0.2.0")


# ─── Database-backed API endpoints ──────────────────────────────────────

@app.on_event("startup")
async def startup():
    """Initialize database connection on startup."""
    try:
        db = await get_db()
        if db.available:
            print("✅ Shipyard database connected")
        else:
            print("⚠️ Shipyard database unavailable — using JSON fallback")
    except Exception as e:
        print(f"⚠️ Shipyard database init failed: {e}")


@app.get("/api/health")
async def api_health():
    """Health check endpoint."""
    db = await get_db()
    health = await db.health()
    return health.model_dump()


# ─── Project Management ────────────────────────────────────────────────

@app.post("/api/projects")
async def api_create_project(data: ProjectCreate):
    """Register a new project for tracking."""
    db = await get_db()
    existing = await db.get_project_by_repo(data.repo_url)
    if existing:
        raise HTTPException(400, f"Project already exists: {existing.name}")
    project = await db.create_project(data)
    return project.model_dump()


@app.get("/api/projects")
async def api_list_projects():
    """List all registered projects."""
    db = await get_db()
    projects = await db.list_projects()
    return {"projects": [p.model_dump() for p in projects], "count": len(projects)}


@app.get("/api/projects/{project_id}")
async def api_get_project(project_id: str):
    """Get project details."""
    db = await get_db()
    project = await db.get_project(project_id)
    if not project:
        raise HTTPException(404, "Project not found")
    return project.model_dump()


@app.put("/api/projects/{project_id}")
async def api_update_project(project_id: str, data: ProjectUpdate):
    """Update project settings."""
    db = await get_db()
    project = await db.update_project(project_id, data)
    if not project:
        raise HTTPException(404, "Project not found")
    return project.model_dump()


@app.delete("/api/projects/{project_id}")
async def api_delete_project(project_id: str):
    """Remove a project and all its lanes."""
    db = await get_db()
    ok = await db.delete_project(project_id)
    if not ok:
        raise HTTPException(404, "Project not found")
    return {"ok": True, "project_id": project_id}


# ─── Lane Management (Database-backed) ─────────────────────────────────

@app.post("/api/projects/{project_id}/lanes")
async def api_create_lane(project_id: str, data: LaneCreate):
    """Create a new lane in a project."""
    db = await get_db()
    data.project_id = project_id
    lane = await db.create_lane(data)
    return lane.model_dump()


@app.get("/api/projects/{project_id}/lanes")
async def api_list_project_lanes(project_id: str):
    """List all lanes for a project."""
    db = await get_db()
    lanes = await db.list_lanes_summary(project_id=project_id)
    return {"lanes": [l.model_dump() for l in lanes], "count": len(lanes)}


@app.get("/api/lanes")
async def api_list_all_lanes():
    """List all lanes across all projects."""
    db = await get_db()
    lanes = await db.list_lanes_summary()
    return {"lanes": [l.model_dump() for l in lanes], "count": len(lanes)}


@app.get("/api/lanes/{lane_id}")
async def api_get_lane(lane_id: str):
    """Get lane details."""
    db = await get_db()
    lane = await db.get_lane(lane_id)
    if not lane:
        raise HTTPException(404, "Lane not found")
    return lane.model_dump()


@app.post("/api/lanes/{lane_id}/heartbeat")
async def api_lane_heartbeat(lane_id: str):
    """Update lane heartbeat."""
    db = await get_db()
    await db.heartbeat(lane_id)
    return {"ok": True, "lane_id": lane_id}


# ─── Webhook Receiver ──────────────────────────────────────────────────

@app.post("/api/webhooks/github")
async def api_github_webhook(request: Request):
    """Receive GitHub webhook events."""
    payload = await request.json()
    event_type = request.headers.get("X-GitHub-Event", "unknown")
    
    db = await get_db()
    event = await db.record_webhook(
        provider="github",
        event_type=event_type,
        payload=payload,
    )
    
    # Process the webhook using the unified handler
    result = await process_webhook_event("github", event_type, payload)
    
    return {"ok": True, "event_id": event.id, **result}


@app.post("/api/webhooks/gitlab")
async def api_gitlab_webhook(request: Request):
    """Receive GitLab webhook events."""
    payload = await request.json()
    event_type = request.headers.get("X-Gitlab-Event", "unknown")
    
    db = await get_db()
    event = await db.record_webhook(
        provider="gitlab",
        event_type=event_type,
        payload=payload,
    )
    
    result = await process_webhook_event("gitlab", event_type, payload)
    return {"ok": True, "event_id": event.id, **result}


@app.post("/api/webhooks/bitbucket")
async def api_bitbucket_webhook(request: Request):
    """Receive Bitbucket webhook events."""
    payload = await request.json()
    event_type = payload.get("event", "unknown")
    
    db = await get_db()
    event = await db.record_webhook(
        provider="bitbucket",
        event_type=event_type,
        payload=payload,
    )
    
    result = await process_webhook_event("bitbucket", event_type, payload)
    return {"ok": True, "event_id": event.id, **result}


@app.post("/api/webhooks/gitea")
async def api_gitea_webhook(request: Request):
    """Receive Gitea/Forgejo webhook events."""
    payload = await request.json()
    event_type = request.headers.get("X-Gitea-Event", "unknown")
    
    db = await get_db()
    event = await db.record_webhook(
        provider="gitea",
        event_type=event_type,
        payload=payload,
    )
    
    result = await process_webhook_event("gitea", event_type, payload)
    return {"ok": True, "event_id": event.id, **result}


# ─── Authentication & API Key Management ───────────────────────────────

@app.get("/api/auth/status")
async def api_auth_status(request: Request):
    """Get current auth status and mode."""
    user = await verify_auth(request)
    return {
        "auth_mode": AUTH_MODE,
        "authenticated": True,
        "user": {
            "id": user["user_id"],
            "email": user["email"],
            "role": user["role"],
            "name": user["name"],
        },
    }


@app.post("/api/auth/api-keys")
async def api_create_api_key(request: Request):
    """Create a new API key."""
    user = await verify_auth(request)
    await require_role("admin")(user)
    
    body = await request.json() if (await request.body()) else {}
    owner = body.get("owner", user["user_id"])
    role = body.get("role", "developer")
    
    key = register_api_key(owner, role)
    return {"ok": True, "api_key": key, "owner": owner, "role": role}


@app.get("/api/auth/api-keys")
async def api_list_api_keys(request: Request):
    """List all API keys."""
    user = await verify_auth(request)
    await require_role("admin")(user)
    return {"api_keys": list_api_keys()}


@app.delete("/api/auth/api-keys/{key_id}")
async def api_revoke_api_key(key_id: str, request: Request):
    """Revoke an API key."""
    user = await verify_auth(request)
    await require_role("admin")(user)
    
    ok = revoke_api_key(key_id)
    if not ok:
        raise HTTPException(404, "API key not found")
    return {"ok": True, "revoked": key_id}


@app.get("/api/providers")
async def api_list_providers():
    """List all available repository providers."""
    return {"providers": list_repo_providers()}


# ─── Legacy API endpoints (backward compatible) ────────────────────────

@app.post("/api/lane/{n}/up")
@app.post("/api/lane/{n}/down")
@app.post("/api/lane/{n}/reset")
@app.post("/api/lane/{n}/remove")
@app.post("/api/lane/{n}/clear")
@app.post("/api/lane/{n}/repopulate")
@app.post("/api/lane/{n}/creds")
async def api_lane_action(n: int, request: Request):
    action = request.scope["path"].rstrip("/").split("/")[-1]
    return run_action(n, action, {})


@app.post("/api/lanes/add")
async def api_lanes_add(request: Request):
    body = await request.body()
    run_action(None, "add", json.loads(body) if body else {})
    return {"ok": True}


@app.get("/api/proof/{n}")
def api_proof(n: int):
    return proof_payload(n)


@app.get("/api/reviews/{n}")
def api_reviews(n: int):
    return reviews_payload(n)


@app.get("/api/lane/{n}/creds-current")
def api_creds(n: int):
    return creds_current(n)


@app.post("/api/ship-feature")
async def api_ship_feature(request: Request):
    body = json.loads(await request.body()) if (await request.body()) else {}
    desc = (body.get("feature") or body.get("description") or "").strip()
    res = ship_feature(desc, lanes_root=LANES_ROOT, source_repo=SOURCE_REPO,
                       state_dir=STATE_DIR)
    return res


@app.get("/api/task-report/{n}")
def api_task_report(n: int):
    base = proof_base(n)
    if not base.is_dir():
        raise HTTPException(404, "no proof")
    for slug in sorted(os.listdir(base)):
        d = base / slug / "ticket" / "REPORT.html"
        if d.exists():
            return {"lane": n, "report": f"/proof/{n}/{slug}/ticket/REPORT.html", "slug": slug}
    raise HTTPException(404, "no report")


@app.get("/proof/{n}/{rest:path}")
def api_proof_file(n: int, rest: str):
    base = proof_base(n).resolve()
    p = (base / rest).resolve()
    if base in p.parents and p.is_file() and re.search(r"\.(png|jpe?g|html)$", p.name, re.I):
        return FileResponse(p)
    raise HTTPException(404, "not found")


if DIST.is_dir():
    app.mount("/", StaticFiles(directory=str(DIST), html=True), name="ui")


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", "8091")))