"""Authentication & authorization for Shipyard Platform.

Supports:
- Cloudflare Access (JWT-based, free for 50 users)
- API Key (simple, for programmatic access)
- No auth (development mode)
"""
from __future__ import annotations

import json
import logging
import os
import secrets
from datetime import datetime, timezone
from typing import Any, Callable, Dict, Optional

import httpx
from fastapi import HTTPException, Request
from fastapi.responses import JSONResponse

LOGGER = logging.getLogger(__name__)

# ─── Configuration ───────────────────────────────────────────────────────

# Read from environment
AUTH_MODE = os.environ.get("SHIPYARD_AUTH_MODE", "none")  # none, api_key, cloudflare
CF_AUDIENCE = os.environ.get("CF_ACCESS_AUDIENCE", "")
CF_TEAM_DOMAIN = os.environ.get("CF_ACCESS_TEAM_DOMAIN", "")
CF_CERT_URL = f"https://{CF_TEAM_DOMAIN}.cloudflareaccess.com/cdn-cgi/access/certs" if CF_TEAM_DOMAIN else ""

# In-memory API key store (for development)
# In production, store these in the database
_api_keys: Dict[str, Dict[str, Any]] = {}


def generate_api_key(prefix: str = "sp") -> str:
    """Generate a new API key with the given prefix."""
    return f"{prefix}_{secrets.token_urlsafe(32)}"


def register_api_key(owner: str, role: str = "admin") -> str:
    """Register a new API key for a user."""
    key = generate_api_key()
    _api_keys[key] = {
        "owner": owner,
        "role": role,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "last_used": None,
    }
    return key


def revoke_api_key(key: str) -> bool:
    """Revoke an API key."""
    return _api_keys.pop(key, None) is not None


def list_api_keys() -> Dict[str, Dict[str, Any]]:
    """List all registered API keys (without exposing the full key)."""
    return {
        k[:8] + "..." + k[-4:]: v
        for k, v in _api_keys.items()
    }


# ─── Authentication Middleware ───────────────────────────────────────────

async def verify_auth(request: Request) -> Dict[str, Any]:
    """Verify authentication for the request.

    Returns user info dict with at minimum:
    - user_id: str
    - email: str
    - role: str (admin, developer, viewer)

    Raises HTTPException(401) if authentication fails.
    """
    if AUTH_MODE == "none":
        # Development mode — no auth required
        return {
            "user_id": "dev",
            "email": "dev@localhost",
            "role": "admin",
            "name": "Development User",
        }

    if AUTH_MODE == "api_key":
        return await _verify_api_key(request)

    if AUTH_MODE == "cloudflare":
        return await _verify_cloudflare_access(request)

    return {"user_id": "unknown", "email": "", "role": "viewer", "name": "Unknown"}


async def _verify_api_key(request: Request) -> Dict[str, Any]:
    """Verify API key from X-API-Key header."""
    api_key = request.headers.get("x-api-key") or request.headers.get("X-API-Key")
    if not api_key:
        raise HTTPException(401, "Missing x-api-key header")

    key_info = _api_keys.get(api_key)
    if not key_info:
        raise HTTPException(401, "Invalid API key")

    # Update last used
    key_info["last_used"] = datetime.now(timezone.utc).isoformat()

    return {
        "user_id": key_info["owner"],
        "email": f"{key_info['owner']}@api",
        "role": key_info["role"],
        "name": key_info["owner"],
        "auth_method": "api_key",
    }


async def _verify_cloudflare_access(request: Request) -> Dict[str, Any]:
    """Verify Cloudflare Access JWT token."""
    if not CF_CERT_URL:
        raise HTTPException(401, "Cloudflare Access not configured")

    jwt_token = request.headers.get("Cf-Access-Jwt-Assertion")
    if not jwt_token:
        raise HTTPException(401, "Missing Cf-Access-Jwt-Assertion header")

    try:
        # Fetch Cloudflare Access public keys
        async with httpx.AsyncClient() as client:
            resp = await client.get(CF_CERT_URL, timeout=10)
            if resp.status_code != 200:
                raise HTTPException(401, "Failed to fetch Cloudflare certs")
            certs = resp.json()

        # Verify JWT using the public keys
        import jwt as pyjwt
        from jwt import PyJWKClient

        jwk_client = PyJWKClient(CF_CERT_URL)
        signing_key = jwk_client.get_signing_key_from_jwt(jwt_token)

        claims = pyjwt.decode(
            jwt_token,
            signing_key.key,
            algorithms=["RS256"],
            audience=CF_AUDIENCE,
        )

        return {
            "user_id": claims.get("sub", ""),
            "email": claims.get("email", ""),
            "role": _map_cloudflare_role(claims),
            "name": claims.get("name", claims.get("email", "Unknown")),
            "auth_method": "cloudflare_access",
        }

    except Exception as e:
        LOGGER.warning("Cloudflare Access verification failed: %s", e)
        raise HTTPException(401, f"Authentication failed: {e}")


def _map_cloudflare_role(claims: Dict[str, Any]) -> str:
    """Map Cloudflare Access claims to Shipyard roles."""
    # Cloudflare Access groups are in custom claims
    groups = claims.get("groups", []) or []
    if "admin" in groups:
        return "admin"
    if "developer" in groups or "dev" in groups:
        return "developer"
    return "viewer"


# ─── Authorization Middleware ────────────────────────────────────────────

def require_role(role: str):
    """Decorator to require a specific role for an endpoint."""
    async def wrapper(user: Dict[str, Any]):
        role_hierarchy = {"viewer": 0, "developer": 1, "admin": 2}
        if role_hierarchy.get(user["role"], 0) < role_hierarchy.get(role, 0):
            raise HTTPException(403, f"Requires {role} role or higher")
        return True
    return wrapper


def require_project_access(user: Dict[str, Any], project_owner_id: str) -> bool:
    """Check if user has access to a project."""
    if user["role"] == "admin":
        return True
    # For now, only admin can access all projects
    # In production, check project-level permissions
    return user["user_id"] == project_owner_id


# ─── API Key Management Endpoints ───────────────────────────────────────

# Default API key for development
DEV_API_KEY = register_api_key("dev", "admin")