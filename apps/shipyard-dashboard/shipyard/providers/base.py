"""Abstract base class for repository providers.

Shipyard supports multiple Git providers:
- GitHub (+ GitHub Actions CI)
- GitLab (+ GitLab CI)
- Bitbucket (+ Bitbucket Pipelines)
- Gitea / Forgejo (self-hosted)
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class BranchInfo:
    """Information about a branch in the remote repository."""
    name: str
    sha: str
    pr_url: Optional[str] = None
    pr_number: Optional[int] = None
    ci_status: Optional[str] = None
    ahead_by: int = 0
    behind_by: int = 0


@dataclass
class PRInfo:
    """Information about a Pull Request."""
    number: int
    title: str
    url: str
    state: str = "open"  # open, merged, closed, draft
    head_branch: str = ""
    base_branch: str = ""
    ci_status: Optional[str] = None
    ci_url: Optional[str] = None
    mergeable: Optional[bool] = None
    labels: List[str] = field(default_factory=list)
    created_at: Optional[str] = None
    updated_at: Optional[str] = None


@dataclass
class CIStatus:
    """CI/CD pipeline status."""
    state: str  # pending, running, success, failure, cancelled, skipped
    url: Optional[str] = None
    conclusion: Optional[str] = None
    started_at: Optional[str] = None
    finished_at: Optional[str] = None
    jobs: List[Dict[str, Any]] = field(default_factory=list)


class RepoProvider(ABC):
    """Abstract interface for Git repository providers.

    Each provider implements:
    - Branch management (create, list, delete)
    - Pull Request management (create, get, merge)
    - CI/CD status tracking
    - Webhook processing
    """

    def __init__(self, token: str = None, repo_url: str = None):
        self.token = token
        self.repo_url = repo_url

    @abstractmethod
    async def create_branch(self, repo: str, branch: str,
                            base: str = "main") -> str:
        """Create a branch in the remote repository.

        Returns the SHA of the new branch.
        Uses the remote API (not local git) so it works for any project.
        """
        ...

    @abstractmethod
    async def create_pr(self, repo: str, title: str, body: str,
                        head: str, base: str = "main") -> PRInfo:
        """Create a Pull Request."""
        ...

    @abstractmethod
    async def get_pr(self, repo: str, pr_number: int) -> PRInfo:
        """Get PR details including CI status."""
        ...

    @abstractmethod
    async def list_branches(self, repo: str) -> List[BranchInfo]:
        """List all branches with their PR info."""
        ...

    @abstractmethod
    async def get_ci_status(self, repo: str, ref: str) -> CIStatus:
        """Get CI status for a specific ref (branch or commit SHA)."""
        ...

    @abstractmethod
    async def handle_webhook(self, payload: Dict[str, Any]) -> Optional[str]:
        """Process an incoming webhook payload.

        Returns the action type if recognized, e.g.:
        - 'pr_opened'
        - 'pr_merged'
        - 'pr_closed'
        - 'push'
        - 'ci_completed'
        - None if unknown
        """
        ...

    @abstractmethod
    async def register_webhook(self, repo: str, webhook_url: str,
                               secret: str = None) -> bool:
        """Register a webhook on the remote repository."""
        ...

    @abstractmethod
    async def file_exists(self, repo: str, path: str,
                          ref: str = "main") -> bool:
        """Check if a file exists in the repository."""
        ...

    @abstractmethod
    async def get_file_content(self, repo: str, path: str,
                               ref: str = "main") -> Optional[str]:
        """Get the content of a file from the repository."""
        ...

    @staticmethod
    def parse_repo_url(url: str) -> tuple:
        """Parse a repository URL into (owner, repo_name).

        Supports formats:
        - https://github.com/owner/repo.git
        - git@github.com:owner/repo.git
        - https://gitlab.com/owner/repo
        - etc.
        """
        url = url.rstrip(".git")
        if "://" in url:
            parts = url.split("/")
        elif ":" in url:
            parts = url.replace(":", "/").split("/")
        else:
            return ("", url)
        if len(parts) >= 2:
            return (parts[-2], parts[-1])
        return ("", url)