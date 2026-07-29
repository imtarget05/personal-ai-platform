"""GitHub repository provider implementation."""
from __future__ import annotations

import hashlib
import hmac
import json
import logging
from typing import Any, Dict, List, Optional

import httpx

from .base import BranchInfo, CIStatus, PRInfo, RepoProvider

LOGGER = logging.getLogger(__name__)

GITHUB_API_BASE = "https://api.github.com"


class GitHubProvider(RepoProvider):
    """GitHub + GitHub Actions provider."""

    def __init__(self, token: str = None, repo_url: str = None):
        super().__init__(token, repo_url)
        self._client: Optional[httpx.AsyncClient] = None

    async def _client(self) -> httpx.AsyncClient:
        if self._client is None:
            headers = {
                "Accept": "application/vnd.github.v3+json",
                "User-Agent": "shipyard-platform/0.1.0",
            }
            if self.token:
                headers["Authorization"] = f"Bearer {self.token}"
            self._client = httpx.AsyncClient(base_url=GITHUB_API_BASE, headers=headers, timeout=30)
        return self._client

    def _parse_repo(self, repo: str) -> tuple:
        """Parse 'owner/repo' from various formats."""
        if "/" in repo and not repo.startswith("http"):
            parts = repo.split("/")
            return (parts[-2], parts[-1]) if len(parts) >= 2 else ("", repo)
        return self.parse_repo_url(repo)

    async def create_branch(self, repo: str, branch: str, base: str = "main") -> str:
        owner, repo_name = self._parse_repo(repo)
        client = await self._client()

        # Get base branch SHA
        resp = await client.get(f"/repos/{owner}/{repo_name}/git/refs/heads/{base}")
        resp.raise_for_status()
        base_sha = resp.json()["object"]["sha"]

        # Create new branch
        resp = await client.post(
            f"/repos/{owner}/{repo_name}/git/refs",
            json={"ref": f"refs/heads/{branch}", "sha": base_sha},
        )
        if resp.status_code == 422:
            # Branch already exists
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
        if resp.status_code == 422:
            # PR may already exist — find it
            existing = await client.get(
                f"/repos/{owner}/{repo_name}/pulls",
                params={"head": f"{owner}:{head}", "state": "open"},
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

        # Get branches
        resp = await client.get(f"/repos/{owner}/{repo_name}/branches", params={"per_page": 100})
        resp.raise_for_status()
        branches = resp.json()

        # Get open PRs
        pr_resp = await client.get(
            f"/repos/{owner}/{repo_name}/pulls",
            params={"state": "open", "per_page": 100},
        )
        prs = pr_resp.json() if pr_resp.status_code == 200 else []

        # Map PRs to branches
        pr_by_head = {pr["head"]["ref"]: pr for pr in prs}

        result = []
        for b in branches:
            name = b["name"]
            pr = pr_by_head.get(name)
            ci_status = None
            if pr:
                # Try to get CI status for the PR
                try:
                    ci = await self.get_ci_status(repo, pr["head"]["sha"])
                    ci_status = ci.state
                except Exception:
                    pass

            result.append(BranchInfo(
                name=name,
                sha=b["commit"]["sha"],
                pr_url=pr["html_url"] if pr else None,
                pr_number=pr["number"] if pr else None,
                ci_status=ci_status,
            ))
        return result

    async def get_ci_status(self, repo: str, ref: str) -> CIStatus:
        owner, repo_name = self._parse_repo(repo)
        client = await self._client()

        # Get combined status for the ref
        resp = await client.get(f"/repos/{owner}/{repo_name}/commits/{ref}/status")
        if resp.status_code != 200:
            return CIStatus(state="unknown")

        data = resp.json()
        state = data.get("state", "unknown")
        statuses = data.get("statuses", [])

        # Get check runs for more detailed info
        checks_resp = await client.get(
            f"/repos/{owner}/{repo_name}/commits/{ref}/check-runs",
            params={"per_page": 20},
        )
        jobs = []
        if checks_resp.status_code == 200:
            for run in checks_resp.json().get("check_runs", []):
                jobs.append({
                    "name": run.get("name", ""),
                    "status": run.get("status", ""),
                    "conclusion": run.get("conclusion"),
                    "url": run.get("html_url", ""),
                })

        return CIStatus(
            state=state,
            url=f"https://github.com/{owner}/{repo_name}/commits/{ref}",
            conclusion=state,
            jobs=jobs,
        )

    async def handle_webhook(self, payload: Dict[str, Any]) -> Optional[str]:
        """Process GitHub webhook payload.

        Recognized events:
        - pull_request: opened, closed, merged, synchronize
        - push: branch push
        - check_run: completed
        """
        event_type = payload.get("action", "")
        if "pull_request" in payload:
            pr = payload["pull_request"]
            action = payload.get("action", "")
            if action == "opened":
                return "pr_opened"
            elif action == "closed":
                if pr.get("merged"):
                    return "pr_merged"
                return "pr_closed"
            elif action == "synchronize":
                return "pr_sync"
            elif action == "reopened":
                return "pr_reopened"
        elif "check_run" in payload:
            conclusion = payload["check_run"].get("conclusion")
            if conclusion:
                return f"ci_{conclusion}"
        elif "ref" in payload and "commits" in payload:
            ref = payload.get("ref", "")
            if ref.startswith("refs/heads/"):
                return "push"
        return None

    async def register_webhook(self, repo: str, webhook_url: str,
                               secret: str = None) -> bool:
        owner, repo_name = self._parse_repo(repo)
        client = await self._client()

        config = {"url": webhook_url, "content_type": "json"}
        if secret:
            config["secret"] = secret

        resp = await client.post(
            f"/repos/{owner}/{repo_name}/hooks",
            json={
                "name": "web",
                "active": True,
                "events": ["pull_request", "push", "check_run"],
                "config": config,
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
        """Verify GitHub webhook signature."""
        if not signature_header or not secret:
            return False
        expected = "sha256=" + hmac.new(
            secret.encode(), payload_body, hashlib.sha256
        ).hexdigest()
        return hmac.compare_digest(expected, signature_header)

    def _pr_from_api(self, data: dict) -> PRInfo:
        return PRInfo(
            number=data["number"],
            title=data["title"],
            url=data["html_url"],
            state=data.get("state", "open"),
            head_branch=data.get("head", {}).get("ref", ""),
            base_branch=data.get("base", {}).get("ref", ""),
            mergeable=data.get("mergeable"),
            labels=[l["name"] for l in data.get("labels", [])],
            created_at=data.get("created_at"),
            updated_at=data.get("updated_at"),
        )

    async def close(self):
        if self._client:
            await self._client.aclose()
            self._client = None