"""Shared pytest configuration for HireFlow AI."""

from __future__ import annotations

import pytest


@pytest.fixture(autouse=True)
def _mock_auth_for_agent_tests(request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch) -> None:
    """Provide an authenticated test user for non-auth agent/API tests."""
    if request.node.get_closest_marker("real_auth"):
        return

    monkeypatch.setattr(
        "app.auth.security.extract_bearer_token",
        lambda: "test-bearer-token",
    )
    monkeypatch.setattr(
        "app.auth.security.verify_access_token",
        lambda _token: {
            "id": "test-user-1",
            "email": "test@hireflow.local",
            "full_name": "Test User",
            "email_confirmed": True,
        },
    )
