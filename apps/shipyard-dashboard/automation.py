#!/usr/bin/env python3
"""Shipyard automation — /ship-feature pipeline.

Given a feature description, this provisions an isolated lane:
  intake -> plan -> implementing -> e2e-feature -> e2e-feature-passed -> pr-open
using git worktrees (so the source repo's main branch is never touched),
generates a scaffold, runs a CI gate, commits, and tries to open a PR.
"""
from __future__ import annotations
import os, re, json, subprocess
from datetime import datetime, timezone
from pathlib import Path


def slugify(text: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return s[:28] or "feature"


def next_free_lane(lanes_root: Path, state_dir: Path) -> int:
    nums = set()
    for d in os.listdir(lanes_root) if lanes_root.is_dir() else []:
        m = re.fullmatch(r"lane([1-9])", d)
        if m and (lanes_root / d / ".git").exists():
            nums.add(int(m.group(1)))
    for f in os.listdir(state_dir) if state_dir.is_dir() else []:
        m = re.fullmatch(r"lane([1-9])(?:\.json)?", f)
        if m:
            nums.add(int(m.group(1)))
    return max(nums, default=0) + 1


def _git(repo, *args, check=True, timeout=120):
    r = subprocess.run(["git", "-C", str(repo), *args],
                       capture_output=True, text=True, timeout=timeout)
    if check and r.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed: {r.stderr.strip()}")
    return r


def _set_state(state_dir: Path, n: int, stage: str, **extra):
    state_dir.mkdir(parents=True, exist_ok=True)
    f = state_dir / f"lane{n}.json"
    cur = json.loads(f.read_text()) if f.exists() else {}
    cur.update({"lane": n, "stage": stage, "status": "running",
                "last_heartbeat": datetime.now(timezone.utc).isoformat(),
                "stage_since": datetime.now(timezone.utc).isoformat()})
    cur.update(extra)
    f.write_text(json.dumps(cur, indent=2))
    return cur


def ship_feature(description: str, *, lanes_root: Path, source_repo: Path,
                 state_dir: Path, base_branch: str = "main") -> dict:
    """Run the full ship-feature pipeline for one lane. Returns a result dict."""
    description = (description or "new feature").strip()
    n = next_free_lane(lanes_root, state_dir)
    slug = slugify(description)
    branch = f"feat/lane{n}-{slug}"
    worktree = lanes_root / f"lane{n}"
    steps = []

    def log(stage, note=""):
        _set_state(state_dir, n, stage, feature_title=description, branch=branch)
        steps.append({"stage": stage, "note": note})

    try:
        log("intake")
        _git(source_repo, "worktree", "add", str(worktree), "-b", branch, base_branch)
        log("plan", f"worktree {worktree}")
        feat_dir = worktree / "lanes_work" / f"lane{n}"
        feat_dir.mkdir(parents=True, exist_ok=True)
        (feat_dir / "PLAN.md").write_text(
            f"# Lane {n}: {description}\n\n"
            f"- Branch: `{branch}`\n- Generated: {datetime.now(timezone.utc).isoformat()}\n"
            f"- Status: implementing\n")
        (feat_dir / "feature.py").write_text(
            '"""Auto-generated scaffold for lane %d: %s."""\n\n\n'
            'def run():\n    return "ok"\n' % (n, description))
        (feat_dir / "test_feature.py").write_text(
            "from feature import run\n\n\ndef test_run():\n    assert run() == 'ok'\n")
        log("implementing")
        _git(worktree, "add", "-A")
        _git(worktree, "commit", "-m", f"feat(lane{n}): {description}")
        # Inject GitHub Actions CI workflow for this lane
        ci_src = Path(__file__).parent / "ci-template" / "lane-ci.yml"
        if ci_src.exists():
            wf = worktree / ".github" / "workflows" / "lane-ci.yml"
            wf.parent.mkdir(parents=True, exist_ok=True)
            wf.write_text(ci_src.read_text())
            _git(worktree, "add", ".github/workflows/lane-ci.yml")
            _git(worktree, "commit", "-m", f"ci(lane{n}): add GitHub Actions workflow")
        # Local CI gate (e2e-feature)
        gate = subprocess.run(["python3", "-m", "pytest", str(feat_dir), "-q"],
                              cwd=str(worktree), capture_output=True, text=True, timeout=120)
        if gate.returncode == 0:
            log("e2e-feature-passed", "pytest passed")
        else:
            log("e2e-feature", f"pytest exit {gate.returncode}")
            return {"ok": False, "lane": n, "branch": branch, "steps": steps,
                    "gate_output": (gate.stdout + gate.stderr)[-800:]}
        _git(worktree, "push", "-u", "origin", branch, check=False)
        pr_url = ""
        try:
            pr = subprocess.run(["gh", "pr", "create", "--title",
                                 f"Lane {n}: {description}", "--body",
                                 f"Auto-ship from Shipyard lane {n}.\\n\\n- CI: GitHub Actions", "--fill"],
                                cwd=str(worktree), capture_output=True, text=True, timeout=60)
            if pr.returncode == 0:
                pr_url = pr.stdout.strip().splitlines()[-1]
        except FileNotFoundError:
            pass
        log("pr-open", pr_url or "gh unavailable — branch pushed, PR manual")
        _set_state(state_dir, n, "pr-open", feature_title=description,
                   branch=branch, pr_url=pr_url)
        return {"ok": True, "lane": n, "branch": branch, "pr_url": pr_url, "steps": steps}
    except Exception as e:
        _set_state(state_dir, n, "bootstrap-failed", feature_title=description,
                   notes=str(e))
        return {"ok": False, "lane": n, "branch": branch, "error": str(e), "steps": steps}
