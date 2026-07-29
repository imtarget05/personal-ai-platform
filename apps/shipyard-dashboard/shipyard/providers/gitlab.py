"""GitLab repository provider implementation."""
from __future__ import annotations

import hashlib
import hmac
import logging
from typing import Any, Dict, List, Optional

import httpx

from .base import BranchInfo, CIStatus, PRInfo, RepoProvider

LOGGER = logging.getLogger(__name__)


class GitLabProvider(RepoProvider):
    """GitLab + GitLab CI provider."""

    def __init__(self, token: str = None, repo_url: str = None,
                 gitlab_base: str = "https://gitlab.com"):
        super().__init__(token, repo_url)
        self.gitlab_base = gitlab_base.rstrip("/")
        self._client: Optional[httpx.AsyncClient] = None

    async def _client(self) -> httpx.AsyncClient:
        if self._client is None:
            headers = {
                "User-Agent": "shipyard-platform/0.1.0",
                "Accept": "application/json",
            }
            if self.token:
                headers["Authorization"] = f"Bearer {self.token}"
            self._client = httpx.AsyncClient(
                base_url=f"{self.gitlab_base}/api/v4",
                headers=headers,
                timeout=30,
            )
        return self._client

    def _parse_repo(self, repo: str) -> tuple:
        """Parse repo URL into (project_path, project_id)."""
        repo = repo.rstrip(".git")
        if "gitlab.com" in repo or "://" in repo:
            # https://gitlab.com/owner/repo  or  https://gitlab.example.com/group/subgroup/repo
            parts = repo.split("/")
            # Find the project path: everything after the hostname, URL-encoded
            if "://" in repo:
                path = "/".join(parts[3:])  # Skip https://, hostname
            else:
                path = "/".join(parts[1:])
            return (path, "")
        # owner/repo format
        return (repo, "")

    async def _project_id(self, repo: str) -> str:
        """Get numeric project ID from path."""
        path, _ = self._parse_repo(repo)
        client = await self._client()
        resp = await client.get(f"/projects/{path.replace('/', '%2F')}")
        resp.raise_for_status()
        return str(resp.json()["id"])

    async def create_branch(self, repo: str, branch: str, base: str = "main") -> str:
        pid = await self._project_id(repo)
        client = await self._client()

        resp = await client.post(
            f"/projects/{pid}/repository/branches",
            json={"branch": branch, "ref": base},
        )
        if resp.status_code == 409:
            # Branch already exists
            return ""
        resp.raise_for_status()
        return resp.json()["commit"]["id"]

    async def create_pr(self, repo: str, title: str, body: str,
                        head: str, base: str = "main") -> PRInfo:
        pid = await self._project_id(repo)
        client = await self._client()

        resp = await client.post(
            f"/projects/{pid}/merge_requests",
            json={
                "source_branch": head,
                "target_branch": base,
                "title": title,
                "description": body,
            },
        )
        if resp.status_code == 409:
            # MR may already exist
            existing = await client.get(
                f"/projects/{pid}/merge_requests",
                params={"source_branch": head, "state": "opened"},
            )
            if existing.status_code == 200 and existing.json():
                mr = existing.json()[0]
                return self._mr_from_api(mr)
        resp.raise_for_status()
        return self._mr_from_api(resp.json())

    async def get_pr(self, repo: str, pr_number: int) -> PRInfo:
        pid = await self._project_id(repo)
        client = await self._client()

        resp = await client.get(f"/projects/{pid}/merge_requests/{pr_number}")
        resp.raise_for_status()
        return self._mr_from_api(resp.json())

    async def list_branches(self, repo: str) -> List[BranchInfo]:
        pid = await self._project_id(repo)
        client = await self._client()

        resp = await client.get(f"/projects/{pid}/repository/branches", params={"per_page": 100})
        resp.raise_for_status()
        branches = resp.json()

        result = []
        for b in branches:
            result.append(BranchInfo(
                name=b["name"],
                sha=b["commit"]["id"],
                ci_status=b.get("default", False) and "default" or None,
            ))
        return result

    async def get_ci_status(self, repo: str, ref: str) -> CIStatus:
        pid = await self._project_id(repo)
        client = await self._client()

        # Get pipelines for the ref
        resp = await client.get(
            f"/projects/{pid}/pipelines",
            params={"ref": ref, "per_page": 5, "order_by": "updated_at"},
        )
        if resp.status_code != 200:
            return CIStatus(state="unknown")

        pipelines = resp.json()
        if not pipelines:
            return CIStatus(state="unknown")

        latest = pipelines[0]
        jobs = []
        # Get jobs for the latest pipeline
        jobs_resp = await client.get(
            f"/projects/{pid}/pipelines/{latest['id']}/jobs",
            params={"per_page": 20},
        )
        if jobs_resp.status_code == 200:
            for job in jobs_resp.json():
                jobs.append({
                    "name": job.get("name", ""),
                    "status": job.get("status", ""),
                    "stage": job.get("stage", ""),
                    "url": job.get("web_url", ""),
                })

        return CIStatus(
            state=latest.get("status", "unknown"),
            url=latest.get("web_url", ""),
            conclusion=latest.get("status"),
            jobs=jobs,
        )

    async def handle_webhook(self, payload: Dict[str, Any]) -> Optional[str]:
        """Process GitLab webhook payload.

        Events:
        - Merge Request Hook: opened, closed, merged, update
        - Push Hook: branch push
        - Pipeline Hook: pipeline completed
        """
        object_kind = payload.get("object_kind", "")
        event_type = payload.get("event_type", "")

        if object_kind == "merge_request" or event_type == "Merge Request Hook":
            mr = payload.get("object_attributes", {})
            action = mr.get("action", "")
            state = mr.get("state", "")
            if action == "open":
                return "pr_opened"
            elif action == "close":
                return "pr_closed"
            elif action == "merge":
                return "pr_merged"
            elif action == "update":
                return "pr_sync"
        elif object_kind == "push" or event_type == "Push Hook":
            ref = payload.get("ref", "")
            if ref.startswith("refs/heads/"):
                return "push"
        elif object_kind == "pipeline" or event_type == "Pipeline Hook":
            status = payload.get("object_attributes", {}).get("status", "")
            if status in ("success", "failed", "canceled"):
                return f"ci_{status}"
        return None

    async def register_webhook(self, repo: str, webhook_url: str,
                               secret: str = None) -> bool:
        pid = await self._project_id(repo)
        client = await self._client()

        resp = await client.post(
            f"/projects/{pid}/hooks",
            json={
                "url": webhook_url,
                "push_events": True,
                "merge_requests_events": True,
                "pipeline_events": True,
                "token": secret or "",
                "enable_ssl_verification": True,
            },
        )
        return resp.status_code in (200, 201)

    async def file_exists(self, repo: str, path: str, ref: str = "main") -> bool:
        pid = await self._project_id(repo)
        client = await self._client()

        resp = await client.get(
            f"/projects/{pid}/repository/files/{path.lstrip('/').replace('/', '%2F')}",
            params={"ref": ref},
        )
        return resp.status_code == 200

    async def get_file_content(self, repo: str, path: str,
                               ref: str = "main") -> Optional[str]:
        pid = await self._project_id(repo)
        client = await self._client()

        resp = await client.get(
            f"/projects/{pid}/repository/files/{path.lstrip('/').replace('/', '%2F')}",
            params={"ref": ref},
        )
        if resp.status_code != 200:
            return None
        data = resp.json()
        import base64
        return base64.b64decode(data["content"]).decode("utf-8")

    def verify_webhook_signature(self, payload_body: bytes,
                                 signature_header: str, secret: str) -> bool:
        """GitLab uses X-Gitlab-Token header for webhook verification."""
        if not secret:
            return False
        return signature_header == secret

    def _mr_from_api(self, data: dict) -> PRInfo:
        return PRInfo(
            number=data.get("iid", data.get("id", 0)),
            title=data.get("title", ""),
            url=data.get("web_url", ""),
            state=data.get("state", "open"),
            head_branch=data.get("source_branch", ""),
            base_branch=data.get("target_branch", ""),
            created_at=data.get("created_at"),
            updated_at=data.get("updated_at"),
        )

    async def close(self):
        if self._client:
            await self._client.aclose()
            self._client = None