"""Repository providers for Shipyard Platform.

Providers:
- GitHub (+ GitHub Actions CI)
- GitLab (+ GitLab CI, including self-hosted)
- Bitbucket Cloud (+ Bitbucket Pipelines)
- Gitea / Forgejo (self-hosted)

Use the factory to auto-detect the provider from a repo URL:
    >>> from shipyard.providers import get_provider
    >>> provider = get_provider(repo_url="https://github.com/owner/repo.git")
"""
from .base import RepoProvider, BranchInfo, PRInfo, CIStatus
from .github import GitHubProvider
from .gitlab import GitLabProvider
from .bitbucket import BitbucketProvider
from .gitea import GiteaProvider
from .factory import get_provider, list_providers, PROVIDER_REGISTRY
