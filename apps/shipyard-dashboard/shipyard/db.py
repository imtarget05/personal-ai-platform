"""Database layer for Shipyard Platform — PostgreSQL-backed state management."""
from __future__ import annotations

import json
import logging
import os
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from .models import (
    CIRun, HealthStatus, Lane, LaneCreate, LaneStage, LaneSummary,
    Project, ProjectCreate, ProjectUpdate, WebhookEvent,
)

LOGGER = logging.getLogger(__name__)

# SQL schema for Shipyard tables
SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS shipyard_projects (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    repo_url TEXT NOT NULL,
    repo_provider TEXT NOT NULL DEFAULT 'github',
    repo_token TEXT,
    webhook_secret TEXT,
    default_branch TEXT DEFAULT 'main',
    owner_id TEXT DEFAULT '',
    settings JSONB DEFAULT '{}',
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS shipyard_lanes (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL REFERENCES shipyard_projects(id) ON DELETE CASCADE,
    lane_number INTEGER NOT NULL,
    feature_title TEXT NOT NULL,
    branch TEXT DEFAULT '',
    source_branch TEXT DEFAULT 'main',
    pr_url TEXT,
    pr_number INTEGER,
    ci_run_id TEXT,
    status TEXT DEFAULT 'running',
    stage TEXT DEFAULT 'intake',
    mode TEXT DEFAULT 'ship',
    stage_since TIMESTAMPTZ DEFAULT NOW(),
    last_heartbeat TIMESTAMPTZ DEFAULT NOW(),
    gate_decision TEXT DEFAULT '',
    ci_status TEXT DEFAULT '',
    qc_dev TEXT DEFAULT '',
    notes TEXT DEFAULT '',
    metadata JSONB DEFAULT '{}',
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE(project_id, lane_number)
);

CREATE TABLE IF NOT EXISTS shipyard_lane_stages (
    id TEXT PRIMARY KEY,
    lane_id TEXT NOT NULL REFERENCES shipyard_lanes(id) ON DELETE CASCADE,
    stage TEXT NOT NULL,
    status TEXT DEFAULT 'completed',
    output TEXT,
    duration_ms INTEGER,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS shipyard_ci_runs (
    id TEXT PRIMARY KEY,
    lane_id TEXT NOT NULL REFERENCES shipyard_lanes(id) ON DELETE CASCADE,
    provider TEXT DEFAULT 'github_actions',
    run_id TEXT NOT NULL,
    status TEXT DEFAULT 'pending',
    url TEXT,
    started_at TIMESTAMPTZ,
    finished_at TIMESTAMPTZ,
    conclusion TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS shipyard_webhook_events (
    id TEXT PRIMARY KEY,
    project_id TEXT REFERENCES shipyard_projects(id) ON DELETE SET NULL,
    provider TEXT NOT NULL DEFAULT 'github',
    event_type TEXT NOT NULL,
    payload JSONB DEFAULT '{}',
    processed BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_lanes_project ON shipyard_lanes(project_id);
CREATE INDEX IF NOT EXISTS idx_lanes_status ON shipyard_lanes(status);
CREATE INDEX IF NOT EXISTS idx_lane_stages_lane ON shipyard_lane_stages(lane_id);
CREATE INDEX IF NOT EXISTS idx_ci_runs_lane ON shipyard_ci_runs(lane_id);
CREATE INDEX IF NOT EXISTS idx_webhook_processed ON shipyard_webhook_events(processed);
"""


class Database:
    """PostgreSQL-backed state manager for Shipyard."""

    def __init__(self, dsn: str = None):
        raw_dsn = dsn or os.environ.get(
            "SHIPYARD_DATABASE_URL",
            os.environ.get(
                "DATABASE_URL",
                "postgresql+asyncpg://pap:pap_secret@localhost:5432/pap_db",
            ),
        )
        # asyncpg expects "postgresql://" not "postgresql+asyncpg://"
        self.dsn = raw_dsn.replace("postgresql+asyncpg://", "postgresql://")
        self._pool = None
        self._ready = False

    async def connect(self):
        """Initialize database connection pool and create tables."""
        if self._ready:
            return
        try:
            import asyncpg
            self._pool = await asyncpg.create_pool(self.dsn, min_size=1, max_size=5)
            # Create tables
            async with self._pool.acquire() as conn:
                await conn.execute(SCHEMA_SQL)
            self._ready = True
            LOGGER.info("Shipyard database connected and schema initialized.")
        except Exception as e:
            LOGGER.warning("Shipyard database unavailable (will use fallback): %s", e)
            self._ready = False

    async def disconnect(self):
        if self._pool:
            await self._pool.close()
            self._pool = None
            self._ready = False

    @property
    def available(self) -> bool:
        return self._ready and self._pool is not None

    # ─── Projects ───────────────────────────────────────────────────────

    async def create_project(self, data: ProjectCreate) -> Project:
        project = Project(
            name=data.name,
            repo_url=data.repo_url,
            repo_provider=data.repo_provider,
            repo_token=data.repo_token,
            webhook_secret=data.webhook_secret,
            default_branch=data.default_branch or "main",
        )
        if not self.available:
            return project
        async with self._pool.acquire() as conn:
            await conn.execute(
                """INSERT INTO shipyard_projects
                   (id, name, repo_url, repo_provider, repo_token, webhook_secret,
                    default_branch, owner_id, settings, created_at, updated_at)
                   VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11)""",
                project.id, project.name, project.repo_url, project.repo_provider,
                project.repo_token, project.webhook_secret, project.default_branch,
                project.owner_id, json.dumps(project.settings),
                project.created_at, project.updated_at,
            )
        return project

    async def get_project(self, project_id: str) -> Optional[Project]:
        if not self.available:
            return None
        async with self._pool.acquire() as conn:
            row = await conn.fetchrow(
                "SELECT * FROM shipyard_projects WHERE id = $1", project_id
            )
            if row:
                return Project(**dict(row))
        return None

    async def get_project_by_repo(self, repo_url: str) -> Optional[Project]:
        if not self.available:
            return None
        async with self._pool.acquire() as conn:
            row = await conn.fetchrow(
                "SELECT * FROM shipyard_projects WHERE repo_url = $1", repo_url
            )
            if row:
                return Project(**dict(row))
        return None

    async def list_projects(self) -> List[Project]:
        if not self.available:
            return []
        async with self._pool.acquire() as conn:
            rows = await conn.fetch(
                "SELECT * FROM shipyard_projects ORDER BY created_at DESC"
            )
            return [Project(**dict(r)) for r in rows]

    async def update_project(self, project_id: str, data: ProjectUpdate) -> Optional[Project]:
        if not self.available:
            return None
        updates = data.model_dump(exclude_unset=True)
        if not updates:
            return await self.get_project(project_id)
        updates["updated_at"] = datetime.now(timezone.utc).isoformat()
        sets = ", ".join(f"{k} = ${i+1}" for i, k in enumerate(updates.keys()))
        vals = list(updates.values())
        async with self._pool.acquire() as conn:
            await conn.execute(
                f"UPDATE shipyard_projects SET {sets} WHERE id = ${len(vals)+1}",
                *vals, project_id,
            )
        return await self.get_project(project_id)

    async def delete_project(self, project_id: str) -> bool:
        if not self.available:
            return False
        async with self._pool.acquire() as conn:
            r = await conn.execute(
                "DELETE FROM shipyard_projects WHERE id = $1", project_id
            )
            return r != "DELETE 0"

    # ─── Lanes ──────────────────────────────────────────────────────────

    async def next_lane_number(self, project_id: str) -> int:
        if not self.available:
            return 1
        async with self._pool.acquire() as conn:
            row = await conn.fetchrow(
                "SELECT COALESCE(MAX(lane_number), 0) + 1 AS next FROM shipyard_lanes WHERE project_id = $1",
                project_id,
            )
            return row["next"] if row else 1
        return 1

    async def create_lane(self, data: LaneCreate) -> Lane:
        lane_number = await self.next_lane_number(data.project_id)
        lane = Lane(
            project_id=data.project_id,
            lane_number=lane_number,
            feature_title=data.feature_title,
            source_branch=data.source_branch or "main",
            branch=f"feat/lane{lane_number}-{_slugify(data.feature_title)}",
            stage="intake",
            status="running",
        )
        if not self.available:
            return lane
        async with self._pool.acquire() as conn:
            await conn.execute(
                """INSERT INTO shipyard_lanes
                   (id, project_id, lane_number, feature_title, branch, source_branch,
                    status, stage, mode, stage_since, last_heartbeat, metadata, created_at, updated_at)
                   VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14)""",
                lane.id, lane.project_id, lane.lane_number, lane.feature_title,
                lane.branch, lane.source_branch, lane.status, lane.stage, lane.mode,
                lane.stage_since, lane.last_heartbeat,
                json.dumps(lane.metadata), lane.created_at, lane.updated_at,
            )
        return lane

    async def get_lane(self, lane_id: str) -> Optional[Lane]:
        if not self.available:
            return None
        async with self._pool.acquire() as conn:
            row = await conn.fetchrow(
                "SELECT * FROM shipyard_lanes WHERE id = $1", lane_id
            )
            if row:
                return Lane(**dict(row))
        return None

    async def get_project_lanes(self, project_id: str) -> List[Lane]:
        if not self.available:
            return []
        async with self._pool.acquire() as conn:
            rows = await conn.fetch(
                "SELECT * FROM shipyard_lanes WHERE project_id = $1 ORDER BY lane_number",
                project_id,
            )
            return [Lane(**dict(r)) for r in rows]

    async def update_lane(self, lane_id: str, **updates) -> Optional[Lane]:
        if not self.available:
            return None
        if not updates:
            return await self.get_lane(lane_id)
        updates["updated_at"] = datetime.now(timezone.utc).isoformat()
        sets = ", ".join(f"{k} = ${i+1}" for i, k in enumerate(updates.keys()))
        vals = list(updates.values())
        async with self._pool.acquire() as conn:
            await conn.execute(
                f"UPDATE shipyard_lanes SET {sets} WHERE id = ${len(vals)+1}",
                *vals, lane_id,
            )
        return await self.get_lane(lane_id)

    async def set_lane_stage(self, lane_id: str, stage: str,
                             status: str = "completed", output: str = None) -> LaneStage:
        ls = LaneStage(lane_id=lane_id, stage=stage, status=status, output=output)
        if self.available:
            async with self._pool.acquire() as conn:
                await conn.execute(
                    """INSERT INTO shipyard_lane_stages
                       (id, lane_id, stage, status, output, created_at)
                       VALUES ($1, $2, $3, $4, $5, $6)""",
                    ls.id, ls.lane_id, ls.stage, ls.status, ls.output, ls.created_at,
                )
                await conn.execute(
                    "UPDATE shipyard_lanes SET stage = $1, stage_since = NOW(), "
                    "last_heartbeat = NOW(), updated_at = NOW() WHERE id = $2",
                    stage, lane_id,
                )
        return ls

    async def heartbeat(self, lane_id: str):
        if self.available:
            async with self._pool.acquire() as conn:
                await conn.execute(
                    "UPDATE shipyard_lanes SET last_heartbeat = NOW(), updated_at = NOW() WHERE id = $1",
                    lane_id,
                )

    async def list_lanes_summary(self, project_id: str = None) -> List[LaneSummary]:
        """List all lanes with summary view, optionally filtered by project."""
        if not self.available:
            return []
        async with self._pool.acquire() as conn:
            if project_id:
                rows = await conn.fetch(
                    "SELECT l.*, p.name as project_name FROM shipyard_lanes l "
                    "JOIN shipyard_projects p ON l.project_id = p.id "
                    "WHERE l.project_id = $1 ORDER BY l.lane_number",
                    project_id,
                )
            else:
                rows = await conn.fetch(
                    "SELECT l.*, p.name as project_name FROM shipyard_lanes l "
                    "JOIN shipyard_projects p ON l.project_id = p.id "
                    "ORDER BY l.created_at DESC"
                )
            return [_lane_to_summary(r) for r in rows]

    # ─── CI Runs ────────────────────────────────────────────────────────

    async def create_ci_run(self, lane_id: str, provider: str, run_id: str,
                            url: str = None) -> CIRun:
        run = CIRun(lane_id=lane_id, provider=provider, run_id=run_id, url=url)
        if self.available:
            async with self._pool.acquire() as conn:
                await conn.execute(
                    """INSERT INTO shipyard_ci_runs
                       (id, lane_id, provider, run_id, status, url, created_at)
                       VALUES ($1, $2, $3, $4, $5, $6, $7)""",
                    run.id, run.lane_id, run.provider, run.run_id,
                    run.status, run.url, run.created_at,
                )
        return run

    async def get_lane_ci_runs(self, lane_id: str) -> List[CIRun]:
        if not self.available:
            return []
        async with self._pool.acquire() as conn:
            rows = await conn.fetch(
                "SELECT * FROM shipyard_ci_runs WHERE lane_id = $1 ORDER BY created_at DESC",
                lane_id,
            )
            return [CIRun(**dict(r)) for r in rows]

    # ─── Webhook Events ─────────────────────────────────────────────────

    async def record_webhook(self, provider: str, event_type: str,
                             payload: dict, project_id: str = None) -> WebhookEvent:
        event = WebhookEvent(
            project_id=project_id, provider=provider,
            event_type=event_type, payload=payload,
        )
        if self.available:
            async with self._pool.acquire() as conn:
                await conn.execute(
                    """INSERT INTO shipyard_webhook_events
                       (id, project_id, provider, event_type, payload, processed, created_at)
                       VALUES ($1, $2, $3, $4, $5, $6, $7)""",
                    event.id, event.project_id, event.provider,
                    event.event_type, json.dumps(event.payload),
                    event.processed, event.created_at,
                )
        return event

    # ─── Health ──────────────────────────────────────────────────────────

    async def health(self) -> HealthStatus:
        projects = lanes = active = 0
        db_ok = False
        if self.available:
            async with self._pool.acquire() as conn:
                try:
                    row = await conn.fetchrow("SELECT 1 AS ok")
                    db_ok = row["ok"] == 1
                    projects = (await conn.fetchval("SELECT COUNT(*) FROM shipyard_projects")) or 0
                    lanes = (await conn.fetchval("SELECT COUNT(*) FROM shipyard_lanes")) or 0
                    active = (await conn.fetchval(
                        "SELECT COUNT(*) FROM shipyard_lanes WHERE status = 'running'"
                    )) or 0
                except Exception:
                    db_ok = False
        return HealthStatus(
            status="ok" if db_ok else "degraded",
            projects_count=projects,
            lanes_count=lanes,
            active_lanes=active,
            database=db_ok,
        )


# ─── Helpers ───────────────────────────────────────────────────────────────

def _slugify(text: str) -> str:
    import re
    s = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return s[:28] or "feature"


def _lane_to_summary(row) -> LaneSummary:
    d = dict(row)
    # Calculate progress from stage
    STAGE_ORDER = [
        'intake', 'plan', 'implementing', 'pre-push-gate', 'e2e-feature',
        'e2e-feature-passed', 'integrated-testing', 'review', 'qc', 'gate',
        'pushed-development', 'pr-open', 'done'
    ]
    stage = d.get("stage", "")
    idx = STAGE_ORDER.index(stage) if stage in STAGE_ORDER else -1
    progress = round((idx + 1) / len(STAGE_ORDER) * 100) if idx >= 0 else None

    # Calculate liveness
    from datetime import timezone
    hb = d.get("last_heartbeat")
    age = None
    if hb and hasattr(hb, 'timestamp'):
        age = (datetime.now(timezone.utc) - hb).total_seconds()
    elif hb and isinstance(hb, str):
        try:
            age = (datetime.now(timezone.utc) - datetime.fromisoformat(hb)).total_seconds()
        except Exception:
            pass

    DEAD_SEC = int(os.environ.get("DEAD_SEC", "600"))
    expect = d.get("status") in ("running", "provisioning")
    if not expect:
        liveness = "idle"
    else:
        liveness = "dead" if (age is not None and age > DEAD_SEC) else "active"

    heartbeat_age = round(age) if age is not None else None
    stage_since = d.get("stage_since")
    stage_age = None
    if stage_since and hasattr(stage_since, 'timestamp'):
        stage_age = round((datetime.now(timezone.utc) - stage_since).total_seconds())
    elif stage_since and isinstance(stage_since, str):
        try:
            stage_age = round((datetime.now(timezone.utc) - datetime.fromisoformat(stage_since)).total_seconds())
        except Exception:
            pass

    return LaneSummary(
        lane=d.get("lane_number", 0),
        stage=stage or "no-state",
        status=d.get("status", "idle"),
        feature_title=d.get("feature_title", ""),
        branch=d.get("branch", ""),
        pr_url=d.get("pr_url"),
        gate_decision=d.get("gate_decision", ""),
        ci_status=d.get("ci_status", ""),
        qc_dev=d.get("qc_dev", ""),
        mode=d.get("mode", "ship"),
        last_heartbeat=str(hb) if hb else "",
        notes=d.get("notes", ""),
        progress=progress,
        liveness=liveness,
        heartbeat_age_sec=heartbeat_age,
        stage_age_sec=stage_age,
        project_id=d.get("project_id"),
        project_name=d.get("project_name"),
    )


# ─── Singleton ─────────────────────────────────────────────────────────────

_db: Optional[Database] = None


async def get_db() -> Database:
    global _db
    if _db is None:
        _db = Database()
        await _db.connect()
    return _db