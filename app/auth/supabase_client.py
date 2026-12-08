"""Supabase client factory for HireFlow AI authentication and RLS-scoped data access."""

from __future__ import annotations

import os
from typing import Optional

from supabase import Client, ClientOptions, create_client


class AuthConfigurationError(Exception):
    """Raised when required Supabase environment variables are not configured."""


class AuthServiceError(Exception):
    """Raised when an upstream Supabase authentication or database call fails."""


def _get_supabase_credentials() -> tuple[str, str]:
    url = os.getenv("SUPABASE_URL", "").strip()
    anon_key = os.getenv("SUPABASE_ANON_KEY", "").strip()
    if not url or not anon_key:
        raise AuthConfigurationError(
            "Supabase authentication is not configured. Set SUPABASE_URL and SUPABASE_ANON_KEY."
        )
    return url, anon_key


def is_supabase_configured() -> bool:
    """Return True when SUPABASE_URL and SUPABASE_ANON_KEY are both set."""
    return bool(os.getenv("SUPABASE_URL", "").strip() and os.getenv("SUPABASE_ANON_KEY", "").strip())


def get_supabase_anon_client() -> Client:
    """Create a stateless Supabase client using the public anon key."""
    url, anon_key = _get_supabase_credentials()
    options = ClientOptions(auto_refresh_token=False, persist_session=False)
    return create_client(url, anon_key, options=options)


def get_supabase_user_client(access_token: str) -> Client:
    """Create a stateless Supabase client authenticated as the user's JWT for RLS."""
    client = get_supabase_anon_client()
    client.postgrest.auth(access_token)
    return client


def get_supabase_admin_client() -> Optional[Client]:
    """Create a Supabase service-role client if SUPABASE_SERVICE_ROLE_KEY is configured."""
    url = os.getenv("SUPABASE_URL", "").strip()
    service_key = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "").strip()
    if not url or not service_key:
        return None
    options = ClientOptions(auto_refresh_token=False, persist_session=False)
    return create_client(url, service_key, options=options)
