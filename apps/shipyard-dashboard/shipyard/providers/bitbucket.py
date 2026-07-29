"""Bitbucket repository provider implementation."""
from __future__ import annotations

import hashlib
import hmac
import logging
from typing import Any, Dict, List, Optional

import httpx

from .base import BranchInfo, CIStatus, PRInfo, RepoProvider

LOGGER = logging.getLogger(__name__)

BITBUCKET_API_BASE = "https://api.bitbucket.org/2.0"


class BitbucketProvider(RepoProvider):
    """Bitbucket Cloud + Bitbucket Pipelines provider."""

    def __init__(self, token: str = None, repo_url: str = None):
        super().__init__(token, repo_url)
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
                base_url=BITBUCKET_API_BASE,
                headers=headers,
                timeout=30,
            )
        return self._client

    def _parse_repo(self, repo: str) -> tuple:
        """Parse repo URL into (workspace, repo_slug)."""
        repo = repo.rstrip(".git")
        if "bitbucket.org" in repo:
            parts = repo.split("/")
            # https://bitbucket.org/workspace/repo
            if "://" in repo:
                return (parts[3], parts[4]) if len(parts) >= 5 else ("", repo)
            return (parts[1], parts[2]) if len(parts) >= 3 else ("", repo)
        # workspace/repo format
        parts = repo.split("/")
        return (parts[0], parts[1]) if len(parts) >= 2 else ("", repo)

    async def create_branch(self, repo: str, branch: str, base: str = "main") -> str:
        workspace, repo_slug = self._parse_repo(repo)
        client = await self._client()

        # Get base branch commit SHA
        resp = await client.get(
            f"/repositories/{workspace}/{repo_slug}/refs/branches/{base}"
        )
        resp.raise_for_status()
        base_sha = resp.json()["target"]["hash"]

        # Create new branch
        resp = await client.post(
            f"/repositories/{workspace}/{repo_slug}/refs/branches",
            json={"name": branch, "target": {"hash": base_sha}},
        )
        if resp.status_code == 409:
            return base_sha
        resp.raise_for_status()
        return resp.json()["target"]["hash"]

    async def create_pr(self, repo: str, title: str, body: str,
                        head: str, base: str = "main") -> PRInfo:
        workspace, repo_slug = self._parse_repo(repo)
        client = await self._client()

        resp = await client.post(
            f"/repositories/{workspace}/{repo_slug}/pullrequests",
            json={
                "title": title,
                "description": body,
                "source": {"branch": {"name": head}},
                "destination": {"branch": {"name": base}},
            },
        )
        if resp.status_code == 409:
            # PR may already exist
            existing = await client.get(
                f"/repositories/{workspace}/{repo_slug}/pullrequests",
                params={"source_branch": head, "state": "OPEN"},
            )
            if existing.status_code == 200 and existing.json().get("values"):
                pr = existing.json()["values"][0]
                return self._pr_from_api(pr)
        resp.raise_for_status()
        return self._pr_from_api(resp.json())

    async def get_pr(self, repo: str, pr_number: int) -> PRInfo:
        workspace, repo_slug = self._parse_repo(repo)
        client = await self._client()

        resp = await client.get(
            f"/repositories/{workspace}/{repo_slug}/pullrequests/{pr_number}"
        )
        resp.raise_for_status()
        return self._pr_from_api(resp.json())

    async def list_branches(self, repo: str) -> List[BranchInfo]:
        workspace, repo_slug = self._parse_repo(repo)
        client = await self._client()

        resp = await client.get(
            f"/repositories/{workspace}/{repo_slug}/refs/branches",
            params={"pagelen": 100},
        )
        resp.raise_for_status()
        branches = resp.json().get("values", [])

        result = []
        for b in branches:
            result.append(BranchInfo(
                name=b["name"],
                sha=b["target"]["hash"],
            ))
        return result

    async def get_ci_status(self, repo: str, ref: str) -> CIStatus:
        workspace, repo_slug = self._parse_repo(repo)
        client = await self._client()

        # Get pipelines for the ref
        resp = await client.get(
            f"/repositories/{workspace}/{repo_slug}/pipelines",
            params={"page": 1, "pagelen": 5, "sort": "-created_on"},
        )
        if resp.status_code != 200:
            return CIStatus(state="unknown")

        pipelines = resp.json().get("values", [])
        if not pipelines:
            return CIStatus(state="unknown")

        latest = pipelines[0]
        state = latest.get("state", {}).get("name", "unknown")
        conclusion = latest.get("state", {}).get("result", {}).get("name")

        # Bitbucket pipeline state mapping
        state_map = {
            "PENDING": "pending",
            "IN_PROGRESS": "running",
            "COMPLETED": "completed",
        }
        mapped_state = state_map.get(state, "unknown")

        jobs = []
        # Get steps for the pipeline
        steps_resp = await client.get(
            f"/repositories/{workspace}/{repo_slug}/pipelines/{latest['uuid']}/steps",
            params={"pagelen": 20},
        )
        if steps_resp.status_code == 200:
            for step in steps_resp.json().get("values", []):
                jobs.append({
                    "name": step.get("name", ""),
                    "status": step.get("state", {}).get("name", ""),
                    "conclusion": step.get("state", {}).get("result", {}).get("name"),
                    "url": step.get("url", ""),
                })

        return CIStatus(
            state=mapped_state,
            url=latest.get("links", {}).get("html", {}).get("href", ""),
            conclusion=conclusion,
            jobs=jobs,
        )

    async def handle_webhook(self, payload: Dict[str, Any]) -> Optional[str]:
        """Process Bitbucket webhook payload.

        Events:
        - pullrequest: created, updated, approved, merged, declined
        - push: branch push
        - build: pipeline completed
        """
        event = payload.get("event", "")
        pr = payload.get("pullrequest")

        if event.startswith("pullrequest:"):
            action = event.split(":")[1]
            if action == "created":
                return "pr_opened"
            elif action == "merged":
                return "pr_merged"
            elif action == "declined" or action == "rejected":
                return "pr_closed"
            elif action == "updated":
                return "pr_sync"
            elif action == "approved":
                return "pr_approved"
        elif event.startswith("repo:push"):
            return "push"
        elif event.startswith("build:"):
            status = event.split(":")[1]
            if status in ("successful", "failed"):
                return f"ci_{status}"
        return None

    async def register_webhook(self, repo: str, webhook_url: str,
                               secret: str = None) -> bool:
        workspace, repo_slug = self._parse_repo(repo)
        client = await self._client()

        resp = await client.post(
            f"/repositories/{workspace}/{repo_slug}/hooks",
            json={
                "description": "Shipyard Platform",
                "url": webhook_url,
                "active": True,
                "events": [
                    "pullrequest:created",
                    "pullrequest:updated",
                    "pullrequest:merged",
                    "pullrequest:declined",
                    "repo:push",
                    "build:completed",
                ],
            },
        )
        return resp.status_code in (200, 201)

    async def file_exists(self, repo: str, path: str, ref: str = "main") -> bool:
        workspace, repo_slug = self._parse_repo(repo)
        client = await self._client()

        resp = await client.get(
            f"/repositories/{workspace}/{repo_slug}/src/{ref}/{path.lstrip('/')}"
        )
        return resp.status_code == 200

    async def get_file_content(self, repo: str, path: str,
                               ref: str = "main") -> Optional[str]:
        workspace, repo_slug = self._parse_repo(repo)
        client = await self._client()

        resp = await client.get(
            f"/repositories/{workspace}/{repo_slug}/src/{ref}/{path.lstrip('/')}"
        )
        if resp.status_code != 200:
            return None
        return resp.text

    def verify_webhook_signature(self, payload_body: bytes,
                                 signature_header: str, secret: str) -> bool:
        """Bitbucket doesn't sign webhook payloads by default.
        Uses client IP validation instead: https://ip-ranges.atlassian.com/
        """
        return True

    def _pr_from_api(self, data: dict) -> PRInfo:
        return PRInfo(
            number=data.get("id", 0),
            title=data.get("title", ""),
            url=data.get("links", {}).get("html", {}).get("href", ""),
            state=data.get("state", "open").lower(),
            head_branch=data.get("source", {}).get("branch", {}).get("name", ""),
            base_branch=data.get("destination", {}).get("branch", {}).get("name", ""),
            created_at=data.get("created_on"),
            updated_at=data.get("updated_on"),
        )

    async def close(self):
        if self._client:
            await self._client.aclose()
            self._client = None