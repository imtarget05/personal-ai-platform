"""Gitea / Forgejo repository provider implementation."""
from __future__ import annotations

import hashlib
import hmac
import logging
from typing import Any, Dict, List, Optional

import httpx

from .base import BranchInfo, CIStatus, PRInfo, RepoProvider

LOGGER = logging.getLogger(__name__)


class GiteaProvider(RepoProvider):
    """Gitea / Forgejo (self-hosted) provider.

    Gitea API is compatible with GitHub API v3 in many ways,
    but uses its own endpoints and host.
    """

    def __init__(self, token: str = None, repo_url: str = None,
                 gitea_base: str = None):
        super().__init__(token, repo_url)
        # Extract base URL from repo URL if not provided
        if gitea_base is None and repo_url:
            for prefix in ("https://", "http://"):
                if repo_url.startswith(prefix):
                    end = repo_url.find("/", len(prefix))
                    if end > 0:
                        gitea_base = repo_url[:end]
                    break
        self.gitea_base = (gitea_base or "https://gitea.com").rstrip("/")
        self._client: Optional[httpx.AsyncClient] = None

    async def _client(self) -> httpx.AsyncClient:
        if self._client is None:
            headers = {
                "User-Agent": "shipyard-platform/0.1.0",
                "Accept": "application/json",
            }
            if self.token:
                headers["Authorization"] = f"token {self.token}"
            self._client = httpx.AsyncClient(
                base_url=f"{self.gitea_base}/api/v1",
                headers=headers,
                timeout=30,
            )
        return self._client

    def _parse_repo(self, repo: str) -> tuple:
        """Parse repo URL into (owner, repo_name)."""
        repo = repo.rstrip(".git")
        if "://" in repo:
            parts = repo.split("/")
            return (parts[-2], parts[-1]) if len(parts) >= 2 else ("", repo)
        parts = repo.split("/")
        return (parts[0], parts[1]) if len(parts) >= 2 else ("", repo)

    async def create_branch(self, repo: str, branch: str, base: str = "main") -> str:
        owner, repo_name = self._parse_repo(repo)
        client = await self._client()

        # Get base branch SHA
        resp = await client.get(f"/repos/{owner}/{repo_name}/git/refs/heads/{base}")
        if resp.status_code != 200:
            # Try 'master' as fallback
            resp = await client.get(f"/repos/{owner}/{repo_name}/git/refs/heads/master")
        resp.raise_for_status()
        base_sha = resp.json()["object"]["sha"]

        # Create new branch
        resp = await client.post(
            f"/repos/{owner}/{repo_name}/git/refs",
            json={"ref": f"refs/heads/{branch}", "sha": base_sha},
        )
        if resp.status_code == 409:
            return base_sha
        resp.raise_for_status()
        return resp.json()["object"]["sha"]

    async def create_pr(self, repo: str, title: str, body: str,
                        head: str, base: str = "main") -> PRInfo:
        owner, repo_name = self._parse_repo(repo)
        client = await self._client()

        resp = await client.post(
            f"/repos/{owner}/{repo_name}/pulls",
            json={"title": title, "body": body, "head": head, "base": base},
        )
        if resp.status_code == 409:
            existing = await client.get(
                f"/repos/{owner}/{repo_name}/pulls",
                params={"head": head, "state": "open"},
            )
            if existing.status_code == 200 and existing.json():
                pr = existing.json()[0]
                return self._pr_from_api(pr)
        resp.raise_for_status()
        return self._pr_from_api(resp.json())

    async def get_pr(self, repo: str, pr_number: int) -> PRInfo:
        owner, repo_name = self._parse_repo(repo)
        client = await self._client()

        resp = await client.get(f"/repos/{owner}/{repo_name}/pulls/{pr_number}")
        resp.raise_for_status()
        return self._pr_from_api(resp.json())

    async def list_branches(self, repo: str) -> List[BranchInfo]:
        owner, repo_name = self._parse_repo(repo)
        client = await self._client()

        resp = await client.get(
            f"/repos/{owner}/{repo_name}/branches",
            params={"limit": 100},
        )
        resp.raise_for_status()
        branches = resp.json()

        result = []
        for b in branches:
            result.append(BranchInfo(
                name=b["name"],
                sha=b["commit"]["id"],
            ))
        return result

    async def get_ci_status(self, repo: str, ref: str) -> CIStatus:
        """Gitea doesn't have native CI. Return unknown."""
        return CIStatus(state="unknown")

    async def handle_webhook(self, payload: Dict[str, Any]) -> Optional[str]:
        """Process Gitea webhook payload.

        Events:
        - pull_request: opened, closed, merged, synchronized
        - push: branch push
        """
        action = payload.get("action", "")
        pr = payload.get("pull_request")

        if pr:
            if action == "opened":
                return "pr_opened"
            elif action == "closed":
                if pr.get("merged"):
                    return "pr_merged"
                return "pr_closed"
            elif action == "synchronized":
                return "pr_sync"
            elif action == "reopened":
                return "pr_reopened"
        elif "ref" in payload and "commits" in payload:
            ref = payload.get("ref", "")
            if ref.startswith("refs/heads/"):
                return "push"
        return None

    async def register_webhook(self, repo: str, webhook_url: str,
                               secret: str = None) -> bool:
        owner, repo_name = self._parse_repo(repo)
        client = await self._client()

        resp = await client.post(
            f"/repos/{owner}/{repo_name}/hooks",
            json={
                "type": "gitea",
                "config": {
                    "url": webhook_url,
                    "content_type": "json",
                    "secret": secret or "",
                },
                "events": ["push", "pull_request"],
                "active": True,
            },
        )
        return resp.status_code in (200, 201)

    async def file_exists(self, repo: str, path: str, ref: str = "main") -> bool:
        owner, repo_name = self._parse_repo(repo)
        client = await self._client()

        resp = await client.get(
            f"/repos/{owner}/{repo_name}/contents/{path.lstrip('/')}",
            params={"ref": ref},
        )
        return resp.status_code == 200

    async def get_file_content(self, repo: str, path: str,
                               ref: str = "main") -> Optional[str]:
        owner, repo_name = self._parse_repo(repo)
        client = await self._client()

        resp = await client.get(
            f"/repos/{owner}/{repo_name}/contents/{path.lstrip('/')}",
            params={"ref": ref},
        )
        if resp.status_code != 200:
            return None
        data = resp.json()
        if data.get("encoding") == "base64":
            import base64
            return base64.b64decode(data["content"]).decode("utf-8")
        return data.get("content")

    def verify_webhook_signature(self, payload_body: bytes,
                                 signature_header: str, secret: str) -> bool:
        """Gitea uses X-Hub-Signature-256 for webhook verification."""
        if not signature_header or not secret:
            return False
        expected = "sha256=" + hmac.new(
            secret.encode(), payload_body, hashlib.sha256
        ).hexdigest()
        return hmac.compare_digest(expected, signature_header)

    def _pr_from_api(self, data: dict) -> PRInfo:
        return PRInfo(
            number=data.get("number", 0),
            title=data.get("title", ""),
            url=data.get("html_url", ""),
            state=data.get("state", "open"),
            head_branch=data.get("head", {}).get("label", ""),
            base_branch=data.get("base", {}).get("label", ""),
            created_at=data.get("created_at"),
            updated_at=data.get("updated_at"),
        )

    async def close(self):
        if self._client:
            await self._client.aclose()
            self._client = None