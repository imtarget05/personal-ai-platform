#!/usr/bin/env python3
"""Shipyard Dashboard — FastAPI clone (logic + UI) of github.com/minhduc2803/shipyard."""
from __future__ import annotations
import os, re, json, subprocess, socket
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

import uvicorn
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from automation import ship_feature

HARNESS_ROOT = Path(os.environ.get("HARNESS_ROOT", os.path.dirname(os.path.abspath(__file__))))
STATE_DIR = Path(os.environ.get("STATE_DIR", str(HARNESS_ROOT / "state")))
BIN = HARNESS_ROOT / "bin"
DEAD_SEC = int(os.environ.get("DEAD_SEC", os.environ.get("STALL_SEC", "600")))
FE_BASE_PORT = int(os.environ.get("FE_BASE_PORT", "3000"))
API_BASE_PORT = int(os.environ.get("API_BASE_PORT", "8000"))
PROFILE = os.environ.get("PROFILE", "personal-ai")
PROFILE_DIR = HARNESS_ROOT / "profiles" / PROFILE
DIST = HARNESS_ROOT / "public"
# Where lane worktrees are created, and which repo they fork from.
LANES_ROOT = Path(os.environ.get("LANES_ROOT", "/tmp/shipyard-lanes"))
SOURCE_REPO = Path(os.environ.get("SOURCE_REPO",
    "/Users/mainguyenbinhtan/Downloads/Project/personal-ai-platform"))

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
    nums = set()
    try:
        for d in os.listdir(LANES_ROOT):
            if re.fullmatch(r"lane[1-9]", d) and (LANES_ROOT / d / ".git").exists():
                nums.add(int(d[4]))
    except Exception:
        pass
    try:
        for f in os.listdir(STATE_DIR):
            m = re.fullmatch(r"lane([1-9])(?:\.json)?", f)
            if m:
                nums.add(int(m.group(1)))
    except Exception:
        pass
    return sorted(nums)


def read_lane(n):
    lane = {"lane": n, "stage": "no-state", "status": "idle", "feature_title": "",
        "branch": "", "pr_url": "", "ticket_url": "", "gate_decision": "", "ci_status": "",
        "qc_dev": "", "mode": "ship", "manual_test_url": f"http://localhost:{FE_BASE_PORT + n}",
        "last_heartbeat": "", "notes": ""}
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


app = FastAPI(title="Shipyard Dashboard (FastAPI clone)", version="0.1.0")


@app.get("/api/lanes")
def api_lanes():
    return lanes_payload()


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
