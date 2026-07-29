"""Pydantic models for Shipyard Platform."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class ProjectCreate(BaseModel):
    """Request to register a new project."""
    name: str
    repo_url: str
    repo_provider: str = "github"  # github, gitlab, bitbucket, gitea
    repo_token: Optional[str] = None
    webhook_secret: Optional[str] = None
    default_branch: str = "main"


class ProjectUpdate(BaseModel):
    """Request to update a project."""
    name: Optional[str] = None
    repo_url: Optional[str] = None
    repo_provider: Optional[str] = None
    repo_token: Optional[str] = None
    webhook_secret: Optional[str] = None
    default_branch: Optional[str] = None
    settings: Optional[Dict[str, Any]] = None


class Project(BaseModel):
    """Project in the database."""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    name: str
    repo_url: str
    repo_provider: str = "github"
    repo_token: Optional[str] = None
    webhook_secret: Optional[str] = None
    default_branch: str = "main"
    owner_id: str = ""
    settings: Dict[str, Any] = Field(default_factory=dict)
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    updated_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class LaneCreate(BaseModel):
    """Request to create a new lane."""
    project_id: str
    feature_title: str
    source_branch: Optional[str] = None


class Lane(BaseModel):
    """Feature lane in the database."""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    project_id: str
    lane_number: int
    feature_title: str
    branch: str = ""
    source_branch: str = "main"
    pr_url: Optional[str] = None
    pr_number: Optional[int] = None
    ci_run_id: Optional[str] = None
    status: str = "running"  # running, idle, dead, done
    stage: str = "intake"
    mode: str = "ship"
    stage_since: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    last_heartbeat: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    gate_decision: str = ""
    ci_status: str = ""
    qc_dev: str = ""
    notes: str = ""
    metadata: Dict[str, Any] = Field(default_factory=dict)
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    updated_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class LaneStage(BaseModel):
    """Stage history entry for a lane."""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    lane_id: str
    stage: str
    status: str = "completed"  # completed, failed, running
    output: Optional[str] = None
    duration_ms: Optional[int] = None
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class CIRun(BaseModel):
    """CI/CD run associated with a lane."""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    lane_id: str
    provider: str = "github_actions"  # github_actions, gitlab_ci, jenkins, circleci
    run_id: str
    status: str = "pending"  # pending, running, success, failure, cancelled
    url: Optional[str] = None
    started_at: Optional[str] = None
    finished_at: Optional[str] = None
    conclusion: Optional[str] = None
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class WebhookEvent(BaseModel):
    """Incoming webhook event."""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    project_id: Optional[str] = None
    provider: str = "github"
    event_type: str
    payload: Dict[str, Any] = Field(default_factory=dict)
    processed: bool = False
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class LaneSummary(BaseModel):
    """Summary view of a lane for API responses."""
    lane: int
    stage: str = "no-state"
    status: str = "idle"
    feature_title: str = ""
    branch: str = ""
    pr_url: Optional[str] = None
    ticket_url: Optional[str] = None
    gate_decision: str = ""
    ci_status: str = ""
    qc_dev: str = ""
    mode: str = "ship"
    manual_test_url: Optional[str] = None
    last_heartbeat: str = ""
    notes: str = ""
    git_branch: str = ""
    head: str = ""
    api_up: bool = False
    fe_up: bool = False
    progress: Optional[int] = None
    liveness: str = "idle"  # active, idle, dead
    heartbeat_age_sec: Optional[int] = None
    stage_age_sec: Optional[int] = None
    project_id: Optional[str] = None
    project_name: Optional[str] = None


class ShipFeatureResult(BaseModel):
    """Result of a ship-feature operation."""
    ok: bool
    lane: int
    branch: str = ""
    pr_url: Optional[str] = None
    steps: List[Dict[str, str]] = Field(default_factory=list)
    error: Optional[str] = None
    gate_output: Optional[str] = None
    project_id: Optional[str] = None


class HealthStatus(BaseModel):
    """Health check response."""
    status: str = "ok"
    projects_count: int = 0
    lanes_count: int = 0
    active_lanes: int = 0
    database: bool = False
    timestamp: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())