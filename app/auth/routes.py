"""Authentication & User Profile API routes backed by Supabase Auth."""

from __future__ import annotations

import logging
import os
import re
from typing import Any, Tuple

from flask import Blueprint, Response, g, jsonify, request
from werkzeug.exceptions import BadRequest, UnsupportedMediaType

from app.auth.security import limiter, require_auth, verify_access_token
from app.auth.supabase_client import (
    AuthConfigurationError,
    get_supabase_admin_client,
    get_supabase_anon_client,
    get_supabase_user_client,
)

logger = logging.getLogger(__name__)

auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")

_EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _error(message: str, status_code: int) -> Tuple[Response, int]:
    return jsonify({"success": False, "error": message}), status_code


def _parse_json() -> tuple[dict[str, Any] | None, tuple[Response, int] | None]:
    try:
        payload = request.get_json(force=False, silent=False)
    except UnsupportedMediaType:
        return None, _error("Content-Type must be application/json.", 415)
    except BadRequest:
        return None, _error("Request body must be valid JSON.", 400)
    if not isinstance(payload, dict):
        return None, _error("Request body must be a JSON object.", 400)
    return payload, None


def _validate_password_strength(password: Any) -> str | None:
    if not isinstance(password, str) or len(password) < 8:
        return "Password must be at least 8 characters long."
    if not any(ch.isalpha() for ch in password) or not any(ch.isdigit() for ch in password):
        return "Password must include at least one letter and one number."
    return None


def _validate_email(email: Any) -> str | None:
    if not isinstance(email, str) or not _EMAIL_REGEX.match(email.strip()):
        return "Please provide a valid email address."
    return None


def _frontend_redirect_url(path: str = "") -> str:
    base = os.getenv("FRONTEND_URL", "http://127.0.0.1:5173").rstrip("/")
    return f"{base}{path}"


@auth_bp.post("/register")
@limiter.limit("5 per minute")
def register() -> Tuple[Response, int]:
    """Register a new user via Supabase Auth."""
    payload, err = _parse_json()
    if err or payload is None:
        return err  # type: ignore[return-value]

    full_name = payload.get("full_name", "")
    email = payload.get("email", "")
    password = payload.get("password", "")
    confirm_password = payload.get("confirm_password", "")
    terms_accepted = payload.get("terms_accepted", False)

    if not isinstance(full_name, str) or not full_name.strip():
        return _error("Full name is required.", 400)

    email_err = _validate_email(email)
    if email_err:
        return _error(email_err, 400)

    pwd_err = _validate_password_strength(password)
    if pwd_err:
        return _error(pwd_err, 400)

    if password != confirm_password:
        return _error("Passwords do not match.", 400)

    if terms_accepted is not True:
        return _error("You must accept the terms and conditions.", 400)

    try:
        client = get_supabase_anon_client()
        res = client.auth.sign_up(
            {
                "email": email.strip().lower(),
                "password": password,
                "options": {
                    "data": {"full_name": full_name.strip()},
                    "email_redirect_to": _frontend_redirect_url("/"),
                },
            }
        )
    except AuthConfigurationError as exc:
        return _error(str(exc), 503)
    except Exception as exc:
        msg = str(exc).lower()
        if "already registered" in msg or "already exists" in msg:
            return _error("An account with this email already exists.", 409)
        logger.warning("Supabase registration failed: %s", type(exc).__name__)
        return _error("Unable to complete registration. Please check your details.", 400)

    user = getattr(res, "user", None)
    session = getattr(res, "session", None)
    if user is None:
        return _error("Registration failed.", 400)

    # Supabase returns empty identities list for duplicate email when email confirmation is enabled
    identities = getattr(user, "identities", None)
    if isinstance(identities, list) and len(identities) == 0:
        return _error("An account with this email already exists.", 409)

    data: dict[str, Any] = {
        "user": {
            "id": str(user.id),
            "email": str(getattr(user, "email", "") or ""),
            "full_name": full_name.strip(),
            "email_confirmed": bool(getattr(user, "email_confirmed_at", None)),
        },
        "requires_email_verification": session is None,
    }
    if session is not None:
        data["access_token"] = session.access_token
        data["refresh_token"] = session.refresh_token
        data["expires_at"] = getattr(session, "expires_at", None)

    return jsonify({"success": True, "data": data}), 201


@auth_bp.post("/login")
@limiter.limit("10 per minute")
def login() -> Tuple[Response, int]:
    """Authenticate an existing user and return a Supabase session."""
    payload, err = _parse_json()
    if err or payload is None:
        return err  # type: ignore[return-value]

    email = payload.get("email", "")
    password = payload.get("password", "")

    email_err = _validate_email(email)
    if email_err:
        return _error(email_err, 400)

    if not isinstance(password, str) or not password:
        return _error("Password is required.", 400)

    try:
        client = get_supabase_anon_client()
        res = client.auth.sign_in_with_password(
            {"email": email.strip().lower(), "password": password}
        )
    except AuthConfigurationError as exc:
        return _error(str(exc), 503)
    except Exception as exc:
        msg = str(exc).lower()
        if "email not confirmed" in msg:
            return _error("Please verify your email address before signing in.", 403)
        return _error("Invalid email or password.", 401)

    user = getattr(res, "user", None)
    session = getattr(res, "session", None)
    if user is None or session is None:
        return _error("Invalid email or password.", 401)

    metadata = getattr(user, "user_metadata", None) or {}
    return (
        jsonify(
            {
                "success": True,
                "data": {
                    "access_token": session.access_token,
                    "refresh_token": session.refresh_token,
                    "expires_at": getattr(session, "expires_at", None),
                    "user": {
                        "id": str(user.id),
                        "email": str(getattr(user, "email", "") or ""),
                        "full_name": str(metadata.get("full_name", "") or ""),
                        "email_confirmed": bool(getattr(user, "email_confirmed_at", None)),
                    },
                },
            }
        ),
        200,
    )


@auth_bp.post("/refresh")
@limiter.limit("20 per minute")
def refresh_session() -> Tuple[Response, int]:
    """Refresh an active Supabase session using a refresh token."""
    payload, err = _parse_json()
    if err or payload is None:
        return err  # type: ignore[return-value]

    refresh_token = payload.get("refresh_token", "")
    if not isinstance(refresh_token, str) or not refresh_token.strip():
        return _error("'refresh_token' is required.", 400)

    try:
        client = get_supabase_anon_client()
        res = client.auth.refresh_session(refresh_token.strip())
    except AuthConfigurationError as exc:
        return _error(str(exc), 503)
    except Exception:
        return _error("Session expired. Please sign in again.", 401)

    session = getattr(res, "session", None)
    user = getattr(res, "user", None)
    if session is None or user is None:
        return _error("Session expired. Please sign in again.", 401)

    metadata = getattr(user, "user_metadata", None) or {}
    return (
        jsonify(
            {
                "success": True,
                "data": {
                    "access_token": session.access_token,
                    "refresh_token": session.refresh_token,
                    "expires_at": getattr(session, "expires_at", None),
                    "user": {
                        "id": str(user.id),
                        "email": str(getattr(user, "email", "") or ""),
                        "full_name": str(metadata.get("full_name", "") or ""),
                        "email_confirmed": bool(getattr(user, "email_confirmed_at", None)),
                    },
                },
            }
        ),
        200,
    )


@auth_bp.post("/logout")
@require_auth
def logout() -> Tuple[Response, int]:
    """Invalidate the current user's Supabase session."""
    try:
        admin = get_supabase_admin_client()
        if admin is not None:
            admin.auth.admin.sign_out(g.access_token)
        else:
            client = get_supabase_anon_client()
            client.auth.set_session(g.access_token, g.access_token)
            client.auth.sign_out()
    except Exception:
        # Even if upstream token already expired, client-side logout succeeds
        logger.info("Supabase sign_out completed with non-fatal upstream notice.")

    return jsonify({"success": True, "data": {"logged_out": True}}), 200


@auth_bp.post("/forgot-password")
@limiter.limit("5 per minute")
def forgot_password() -> Tuple[Response, int]:
    """Send a password reset email via Supabase Auth."""
    payload, err = _parse_json()
    if err or payload is None:
        return err  # type: ignore[return-value]

    email = payload.get("email", "")
    email_err = _validate_email(email)
    if email_err:
        return _error(email_err, 400)

    try:
        client = get_supabase_anon_client()
        client.auth.reset_password_for_email(
            email.strip().lower(),
            {"redirect_to": _frontend_redirect_url("/?mode=reset-password")},
        )
    except AuthConfigurationError as exc:
        return _error(str(exc), 503)
    except Exception:
        logger.warning("Password reset email request encountered an upstream notice.")

    return (
        jsonify(
            {
                "success": True,
                "data": {
                    "message": "If an account exists for that email, a password reset link has been sent."
                },
            }
        ),
        200,
    )


@auth_bp.post("/reset-password")
@limiter.limit("5 per minute")
def reset_password() -> Tuple[Response, int]:
    """Complete password reset using a Supabase recovery access token."""
    payload, err = _parse_json()
    if err or payload is None:
        return err  # type: ignore[return-value]

    access_token = payload.get("access_token", "")
    new_password = payload.get("new_password", "")
    confirm_password = payload.get("confirm_password", "")

    if not isinstance(access_token, str) or not access_token.strip():
        return _error("Recovery access token is required.", 400)

    pwd_err = _validate_password_strength(new_password)
    if pwd_err:
        return _error(pwd_err, 400)

    if new_password != confirm_password:
        return _error("Passwords do not match.", 400)

    try:
        user = verify_access_token(access_token.strip())
        admin = get_supabase_admin_client()
        if admin is not None:
            admin.auth.admin.update_user_by_id(user["id"], {"password": new_password})
        else:
            client = get_supabase_anon_client()
            client.auth.set_session(access_token.strip(), access_token.strip())
            client.auth.update_user({"password": new_password})
    except AuthConfigurationError as exc:
        return _error(str(exc), 503)
    except Exception:
        return _error("Invalid or expired password reset token.", 401)

    return (
        jsonify(
            {
                "success": True,
                "data": {"message": "Password has been reset successfully. Please sign in."},
            }
        ),
        200,
    )


@auth_bp.get("/me")
@require_auth
def get_profile() -> Tuple[Response, int]:
    """Return the authenticated user's profile."""
    profile: dict[str, Any] = {
        "id": g.current_user["id"],
        "email": g.current_user["email"],
        "full_name": g.current_user["full_name"],
        "email_confirmed": g.current_user["email_confirmed"],
        "company": "",
        "role_title": "",
    }
    try:
        db = get_supabase_user_client(g.access_token)
        res = db.table("profiles").select("*").eq("id", g.current_user["id"]).maybe_single().execute()
        row = getattr(res, "data", None)
        if isinstance(row, dict):
            profile["full_name"] = row.get("full_name") or profile["full_name"]
            profile["company"] = row.get("company") or ""
            profile["role_title"] = row.get("role_title") or ""
    except Exception:
        logger.debug("Profiles table lookup fell back to JWT user metadata.")

    return jsonify({"success": True, "data": profile}), 200


@auth_bp.patch("/me")
@require_auth
def update_profile() -> Tuple[Response, int]:
    """Update the authenticated user's own profile fields."""
    payload, err = _parse_json()
    if err or payload is None:
        return err  # type: ignore[return-value]

    full_name = payload.get("full_name")
    company = payload.get("company", "")
    role_title = payload.get("role_title", "")

    if not isinstance(full_name, str) or not full_name.strip():
        return _error("Full name is required.", 400)
    if not isinstance(company, str) or not isinstance(role_title, str):
        return _error("Company and role_title must be strings.", 400)

    try:
        db = get_supabase_user_client(g.access_token)
        db.table("profiles").upsert(
            {
                "id": g.current_user["id"],
                "email": g.current_user["email"],
                "full_name": full_name.strip(),
                "company": company.strip(),
                "role_title": role_title.strip(),
            }
        ).execute()
    except AuthConfigurationError as exc:
        return _error(str(exc), 503)
    except Exception:
        return _error("Unable to update profile.", 500)

    return (
        jsonify(
            {
                "success": True,
                "data": {
                    "id": g.current_user["id"],
                    "email": g.current_user["email"],
                    "full_name": full_name.strip(),
                    "company": company.strip(),
                    "role_title": role_title.strip(),
                    "email_confirmed": g.current_user["email_confirmed"],
                },
            }
        ),
        200,
    )


@auth_bp.post("/change-password")
@require_auth
@limiter.limit("5 per minute")
def change_password() -> Tuple[Response, int]:
    """Change password for the currently authenticated user."""
    payload, err = _parse_json()
    if err or payload is None:
        return err  # type: ignore[return-value]

    current_password = payload.get("current_password", "")
    new_password = payload.get("new_password", "")
    confirm_password = payload.get("confirm_password", "")

    if not isinstance(current_password, str) or not current_password:
        return _error("Current password is required.", 400)

    pwd_err = _validate_password_strength(new_password)
    if pwd_err:
        return _error(pwd_err, 400)

    if new_password != confirm_password:
        return _error("New passwords do not match.", 400)

    try:
        client = get_supabase_anon_client()
        client.auth.sign_in_with_password(
            {"email": g.current_user["email"], "password": current_password}
        )
        admin = get_supabase_admin_client()
        if admin is not None:
            admin.auth.admin.update_user_by_id(g.current_user["id"], {"password": new_password})
        else:
            client.auth.update_user({"password": new_password})
    except AuthConfigurationError as exc:
        return _error(str(exc), 503)
    except Exception:
        return _error("Current password is incorrect.", 401)

    return jsonify({"success": True, "data": {"message": "Password updated successfully."}}), 200
