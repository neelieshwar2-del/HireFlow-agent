"""Authentication middleware, token verification, and rate limiting."""

from __future__ import annotations

import functools
import logging
from typing import Any, Callable

from flask import g, jsonify, request
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

from app.auth.supabase_client import (
    AuthConfigurationError,
    get_supabase_anon_client,
)

logger = logging.getLogger(__name__)

limiter = Limiter(
    key_func=get_remote_address,
    default_limits=[],
    storage_uri="memory://",
)


def extract_bearer_token() -> str | None:
    """Extract Bearer token from the Authorization header."""
    auth_header = request.headers.get("Authorization", "").strip()
    if not auth_header:
        return None
    parts = auth_header.split(None, 1)
    if len(parts) != 2 or parts[0].lower() != "bearer":
        return None
    token = parts[1].strip()
    return token or None


def verify_access_token(token: str) -> dict[str, Any]:
    """Verify a Supabase JWT access token and return normalized user info."""
    client = get_supabase_anon_client()
    response = client.auth.get_user(token)
    user = getattr(response, "user", None)
    if user is None:
        raise ValueError("Invalid or expired authentication token.")

    metadata = getattr(user, "user_metadata", None) or {}
    return {
        "id": str(user.id),
        "email": str(getattr(user, "email", "") or ""),
        "full_name": str(metadata.get("full_name", "") or ""),
        "email_confirmed": bool(getattr(user, "email_confirmed_at", None)),
    }


def require_auth(fn: Callable[..., Any]) -> Callable[..., Any]:
    """Protect a Flask route by verifying the Supabase Bearer JWT."""

    @functools.wraps(fn)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        token = extract_bearer_token()
        if not token:
            return jsonify({"success": False, "error": "Authentication required."}), 401

        try:
            user = verify_access_token(token)
        except AuthConfigurationError as exc:
            return jsonify({"success": False, "error": str(exc)}), 503
        except Exception:
            logger.warning("Rejected unauthorized request with invalid or expired token.")
            return (
                jsonify({"success": False, "error": "Invalid or expired authentication token."}),
                401,
            )

        g.current_user = user
        g.access_token = token
        return fn(*args, **kwargs)

    return wrapper
