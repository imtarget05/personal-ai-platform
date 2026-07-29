"""Provider factory — auto-selects the right provider from a repo URL."""
from __future__ import annotations

from typing import Dict, Optional, Type

from .base import RepoProvider
from .github import GitHubProvider
from .gitlab import GitLabProvider
from .bitbucket import BitbucketProvider
from .gitea import GiteaProvider


# Registry of provider classes by name
PROVIDER_REGISTRY: Dict[str, Type[RepoProvider]] = {
    "github": GitHubProvider,
    "gitlab": GitLabProvider,
    "bitbucket": BitbucketProvider,
    "gitea": GiteaProvider,
    "forgejo": GiteaProvider,
}


def get_provider(
    provider_name: str = None,
    *,
    repo_url: str = None,
    token: str = None,
    gitlab_base: str = None,
    gitea_base: str = None,
) -> RepoProvider:
    """Create a provider instance based on name or repo URL.

    Args:
        provider_name: One of 'github', 'gitlab', 'bitbucket', 'gitea', 'forgejo'.
        repo_url: Repository URL (used for auto-detection if provider_name is None).
        token: API token for the provider.
        gitlab_base: GitLab instance base URL (default: https://gitlab.com).
        gitea_base: Gitea instance base URL (detected from repo_url if not set).

    Returns:
        A configured RepoProvider instance.

    Examples:
        >>> provider = get_provider(repo_url="https://github.com/owner/repo.git")
        >>> provider = get_provider("gitlab", token="glpat-xxx")
        >>> provider = get_provider(repo_url="https://gitlab.example.com/group/project")
    """
    if provider_name is None and repo_url is None:
        raise ValueError("Either provider_name or repo_url must be provided")

    # Auto-detect from repo URL
    if provider_name is None and repo_url:
        provider_name = _detect_provider(repo_url)

    if provider_name is None:
        raise ValueError(f"Could not detect provider from URL: {repo_url}")

    provider_name = provider_name.lower().strip()
    provider_cls = PROVIDER_REGISTRY.get(provider_name)

    if provider_cls is None:
        raise ValueError(
            f"Unknown provider: {provider_name}. "
            f"Available: {', '.join(PROVIDER_REGISTRY.keys())}"
        )

    # Provider-specific initialization
    if provider_name == "gitlab":
        return provider_cls(token=token, repo_url=repo_url, gitlab_base=gitlab_base or "https://gitlab.com")
    elif provider_name in ("gitea", "forgejo"):
        return provider_cls(token=token, repo_url=repo_url, gitea_base=gitea_base)
    else:
        return provider_cls(token=token, repo_url=repo_url)


def _detect_provider(repo_url: str) -> Optional[str]:
    """Detect provider type from a repository URL.

    Supports:
    - https://github.com/owner/repo.git → github
    - git@github.com:owner/repo.git → github
    - https://gitlab.com/owner/repo → gitlab
    - https://gitlab.example.com/group/project → gitlab
    - https://bitbucket.org/workspace/repo → bitbucket
    - https://gitea.com/owner/repo → gitea
    - https://codeberg.org/owner/repo → gitea (Forgejo)
    - https://git.sr.ht/~user/repo → gitea (sourcehut)
    - Any self-hosted GitLab → gitlab (contains 'gitlab' in URL)
    - Any self-hosted Gitea/Forgejo → gitea (contains 'gitea' or 'forgejo' in URL)
    """
    url = repo_url.lower()

    if "github.com" in url:
        return "github"
    elif "gitlab" in url:
        return "gitlab"
    elif "bitbucket.org" in url:
        return "bitbucket"
    elif "gitea" in url:
        return "gitea"
    elif "forgejo" in url:
        return "gitea"  # Forgejo is a Gitea fork
    elif "codeberg.org" in url:
        return "gitea"  # Codeberg runs Forgejo
    elif "git.sr.ht" in url:
        return "gitea"  # sourcehut
    elif "gitlab" in url:
        return "gitlab"
    else:
        # Unknown: try to guess from URL structure
        # Assume GitHub-like API if no other matches
        return None


def list_providers() -> Dict[str, str]:
    """List all available providers with descriptions."""
    return {
        "github": "GitHub + GitHub Actions CI",
        "gitlab": "GitLab + GitLab CI (including self-hosted)",
        "bitbucket": "Bitbucket Cloud + Bitbucket Pipelines",
        "gitea": "Gitea / Forgejo (self-hosted)",
        "forgejo": "Forgejo / Codeberg (Gitea fork)",
    }