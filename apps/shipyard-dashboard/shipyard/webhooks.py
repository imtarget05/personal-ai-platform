"""Webhook handler — processes incoming webhooks and updates lanes."""
from __future__ import annotations

import logging
from typing import Any, Dict, Optional

from .db import get_db
from .models import LaneCreate
from .providers import get_provider

LOGGER = logging.getLogger(__name__)


async def process_webhook_event(
    provider: str,
    event_type: str,
    payload: Dict[str, Any],
    project_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Process a webhook event and update lanes accordingly.

    Args:
        provider: The provider name (github, gitlab, bitbucket, gitea).
        event_type: The webhook event type.
        payload: The webhook payload.
        project_id: The project ID (if known).

    Returns:
        Dict with action taken and details.
    """
    db = await get_db()
    provider_inst = get_provider(provider)
    action = await provider_inst.handle_webhook(payload)

    if not action:
        return {"action": None, "message": "Unknown or unhandled webhook event"}

    # Find the project from the repo URL in the payload
    if not project_id:
        repo_url = _extract_repo_url(payload, provider)
        if repo_url:
            project = await db.get_project_by_repo(repo_url)
            if project:
                project_id = project.id

    result = {"action": action, "project_id": project_id, "event_type": event_type}

    if not project_id:
        return {**result, "message": "No matching project found for this repo"}

    # Process the action
    if action == "pr_opened":
        # Create a new lane from the PR
        lane_data = _extract_pr_data(payload, provider, action)
        if lane_data:
            lane = await db.create_lane(
                LaneCreate(
                    project_id=project_id,
                    feature_title=lane_data["title"],
                    source_branch=lane_data["base"],
                )
            )
            await db.update_lane(
                lane.id,
                branch=lane_data["head"],
                pr_url=lane_data["url"],
                pr_number=lane_data["number"],
                stage="pr-open",
                status="running",
            )
            result["lane_id"] = lane.id
            result["lane_number"] = lane.lane_number
            result["message"] = f"Created lane {lane.lane_number} from PR #{lane_data['number']}"

    elif action == "pr_merged":
        # Mark the lane as done
        branch = _get_head_branch(payload, provider)
        if branch:
            lanes = await db.list_lanes_summary(project_id=project_id)
            for lane_summary in lanes:
                if lane_summary.branch == branch:
                    await db.update_lane(
                        lane_summary.project_id or "",
                        status="done",
                        stage="done",
                    )
                    result["lane_number"] = lane_summary.lane
                    result["message"] = f"Marked lane {lane_summary.lane} as done"
                    break

    elif action == "pr_closed":
        # Mark the lane as idle
        branch = _get_head_branch(payload, provider)
        if branch:
            lanes = await db.list_lanes_summary(project_id=project_id)
            for lane_summary in lanes:
                if lane_summary.branch == branch:
                    await db.update_lane(
                        lane_summary.project_id or "",
                        status="idle",
                        stage="closed",
                    )
                    result["lane_number"] = lane_summary.lane
                    result["message"] = f"Marked lane {lane_summary.lane} as closed"
                    break

    elif action == "pr_sync":
        # Update heartbeat
        branch = _get_head_branch(payload, provider)
        if branch:
            lanes = await db.list_lanes_summary(project_id=project_id)
            for lane_summary in lanes:
                if lane_summary.branch == branch:
                    await db.heartbeat(lane_summary.project_id or "")
                    result["lane_number"] = lane_summary.lane
                    result["message"] = f"Heartbeat for lane {lane_summary.lane}"
                    break

    elif action.startswith("ci_"):
        # Update CI status
        ci_status = action.replace("ci_", "")
        branch = _get_head_branch(payload, provider)
        if branch:
            lanes = await db.list_lanes_summary(project_id=project_id)
            for lane_summary in lanes:
                if lane_summary.branch == branch:
                    await db.update_lane(
                        lane_summary.project_id or "",
                        ci_status=ci_status,
                    )
                    if ci_status == "success":
                        await db.set_lane_stage(
                            lane_summary.project_id or "",
                            "ci-passed",
                            output=f"CI {ci_status}",
                        )
                    result["lane_number"] = lane_summary.lane
                    result["message"] = f"CI {ci_status} for lane {lane_summary.lane}"
                    break

    elif action == "push":
        # Heartbeat for all lanes on this branch
        branch = _extract_branch_from_ref(payload, provider)
        if branch:
            lanes = await db.list_lanes_summary(project_id=project_id)
            for lane_summary in lanes:
                if lane_summary.branch == branch:
                    await db.heartbeat(lane_summary.project_id or "")
                    result["lane_number"] = lane_summary.lane
                    result["message"] = f"Push detected for lane {lane_summary.lane}"
                    break

    return result


def _extract_repo_url(payload: Dict[str, Any], provider: str) -> Optional[str]:
    """Extract the repository clone URL from the webhook payload."""
    repo = payload.get("repository", {}) or {}
    if provider == "github":
        return repo.get("clone_url") or repo.get("html_url")
    elif provider == "gitlab":
        return repo.get("git_http_url") or repo.get("web_url")
    elif provider == "bitbucket":
        links = repo.get("links", {}).get("html", {}) or {}
        return links.get("href")
    elif provider == "gitea":
        return repo.get("clone_url") or repo.get("html_url")
    return None


def _extract_pr_data(
    payload: Dict[str, Any], provider: str, action: str
) -> Optional[Dict[str, Any]]:
    """Extract PR data from webhook payload."""
    pr = payload.get("pull_request") or payload.get("merge_request") or {}
    if not pr:
        return None

    if provider in ("github", "gitea"):
        return {
            "title": pr.get("title", ""),
            "head": pr.get("head", {}).get("ref", ""),
            "base": pr.get("base", {}).get("ref", "main"),
            "url": pr.get("html_url", ""),
            "number": pr.get("number", 0),
        }
    elif provider == "gitlab":
        attrs = payload.get("object_attributes", {})
        return {
            "title": attrs.get("title", pr.get("title", "")),
            "head": attrs.get("source_branch", ""),
            "base": attrs.get("target_branch", "main"),
            "url": attrs.get("url", ""),
            "number": attrs.get("iid", 0),
        }
    elif provider == "bitbucket":
        return {
            "title": pr.get("title", ""),
            "head": pr.get("source", {}).get("branch", {}).get("name", ""),
            "base": pr.get("destination", {}).get("branch", {}).get("name", "main"),
            "url": pr.get("links", {}).get("html", {}).get("href", ""),
            "number": pr.get("id", 0),
        }
    return None


def _get_head_branch(payload: Dict[str, Any], provider: str) -> Optional[str]:
    """Get the head branch from a webhook payload."""
    pr = payload.get("pull_request") or payload.get("merge_request") or {}
    if provider in ("github", "gitea"):
        return pr.get("head", {}).get("ref")
    elif provider == "gitlab":
        attrs = payload.get("object_attributes", {})
        return attrs.get("source_branch") or pr.get("source_branch")
    elif provider == "bitbucket":
        return pr.get("source", {}).get("branch", {}).get("name")
    return None


def _extract_branch_from_ref(payload: Dict[str, Any], provider: str) -> Optional[str]:
    """Extract branch name from a push event ref."""
    ref = payload.get("ref", "")
    if ref.startswith("refs/heads/"):
        return ref[11:]
    return None