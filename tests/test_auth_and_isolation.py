"""Automated tests for Supabase authentication, protected routes, and user data isolation."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any
from unittest.mock import MagicMock

import pytest

from app import create_app

pytestmark = pytest.mark.real_auth


class _FakeTableQuery:
    """In-memory RLS-aware table simulator for two-user isolation tests."""

    def __init__(self, rows: list[dict[str, Any]], table_name: str, user_id: str) -> None:
        self._rows = rows
        self._table_name = table_name
        self._user_id = user_id
        self._op = "select"
        self._filters: dict[str, Any] = {}
        self._payload: dict[str, Any] | None = None

    def select(self, *_args: Any) -> "_FakeTableQuery":
        self._op = "select"
        return self

    def insert(self, payload: dict[str, Any]) -> "_FakeTableQuery":
        self._op = "insert"
        self._payload = payload
        return self

    def upsert(self, payload: dict[str, Any]) -> "_FakeTableQuery":
        self._op = "upsert"
        self._payload = payload
        return self

    def delete(self) -> "_FakeTableQuery":
        self._op = "delete"
        return self

    def eq(self, key: str, value: Any) -> "_FakeTableQuery":
        self._filters[key] = value
        return self

    def order(self, *_args: Any, **_kwargs: Any) -> "_FakeTableQuery":
        return self

    def limit(self, *_args: Any) -> "_FakeTableQuery":
        return self

    def maybe_single(self) -> "_FakeTableQuery":
        return self

    def execute(self) -> SimpleNamespace:
        if self._op == "select":
            matched = [
                r
                for r in self._rows
                if r.get("user_id", r.get("id")) == self._user_id
                and all(r.get(k) == v for k, v in self._filters.items())
            ]
            if self._table_name == "profiles":
                return SimpleNamespace(data=matched[0] if matched else None)
            return SimpleNamespace(data=matched)

        if self._op in {"insert", "upsert"} and self._payload is not None:
            record = {"id": f"rec-{len(self._rows) + 1}", **self._payload}
            self._rows.append(record)
            return SimpleNamespace(data=[record])

        if self._op == "delete":
            deleted = []
            remaining = []
            for r in self._rows:
                owns = r.get("user_id") == self._user_id
                matches = all(r.get(k) == v for k, v in self._filters.items())
                if owns and matches:
                    deleted.append(r)
                else:
                    remaining.append(r)
            self._rows[:] = remaining
            return SimpleNamespace(data=deleted)

        return SimpleNamespace(data=[])


class _FakeSupabaseClient:
    """Fake Supabase client simulating auth and RLS-scoped tables."""

    def __init__(self, store: dict[str, list[dict[str, Any]]], active_user_id: str = "") -> None:
        self._store = store
        self._active_user_id = active_user_id
        self.auth = MagicMock()

    def table(self, name: str) -> _FakeTableQuery:
        return _FakeTableQuery(self._store.setdefault(name, []), name, self._active_user_id)


@pytest.mark.parametrize(
    ("method", "path", "json_body"),
    [
        ("POST", "/api/analyze-job", {"job_description": "Python dev"}),
        ("POST", "/api/parse-resume", {"resume_text": "Jane Doe"}),
        ("POST", "/api/screen-candidate", {"job_description": "JD", "resume": "Res"}),
        ("POST", "/api/rank-candidates", {"job_description": "JD", "candidates": ["Res"]}),
        ("POST", "/api/generate-questions", {"job_description": "JD"}),
        ("POST", "/api/draft-communication", {"message_type": "rejection", "job_description": "JD", "candidate": "C"}),
        ("POST", "/api/run-pipeline", {"job_description": "JD", "candidates": ["Res"]}),
        ("GET", "/api/history", None),
        ("DELETE", "/api/history/rec-1", None),
        ("GET", "/api/auth/me", None),
        ("PATCH", "/api/auth/me", {"full_name": "Hacker"}),
        ("POST", "/api/auth/logout", None),
        ("POST", "/api/auth/change-password", {"current_password": "a", "new_password": "b1", "confirm_password": "b1"}),
    ],
)
def test_protected_endpoints_reject_unauthenticated_requests(
    method: str,
    path: str,
    json_body: dict[str, Any] | None,
) -> None:
    """All protected AI, history, and profile endpoints return 401 without a Bearer token."""
    app = create_app()
    client = app.test_client()

    resp = client.open(path, method=method, json=json_body)
    assert resp.status_code == 401
    assert resp.get_json()["success"] is False


def test_registration_and_duplicate_registration(monkeypatch: pytest.MonkeyPatch) -> None:
    """Registration validates fields, creates user, and rejects duplicate emails with 409."""
    store: dict[str, list[dict[str, Any]]] = {}
    fake_client = _FakeSupabaseClient(store)
    registered_emails: set[str] = set()

    def _sign_up(payload: dict[str, Any]) -> SimpleNamespace:
        email = payload["email"]
        if email in registered_emails:
            return SimpleNamespace(
                user=SimpleNamespace(id="dup", email=email, identities=[]),
                session=None,
            )
        registered_emails.add(email)
        return SimpleNamespace(
            user=SimpleNamespace(id="user-1", email=email, identities=[{"id": "1"}], email_confirmed_at=None),
            session=None,
        )

    fake_client.auth.sign_up.side_effect = _sign_up
    monkeypatch.setattr("app.auth.routes.get_supabase_anon_client", lambda: fake_client)

    client = create_app().test_client()

    # Invalid password / missing terms -> 400
    assert (
        client.post(
            "/api/auth/register",
            json={
                "full_name": "Alice",
                "email": "alice@example.com",
                "password": "short",
                "confirm_password": "short",
                "terms_accepted": True,
            },
        ).status_code
        == 400
    )

    # Valid registration -> 201
    resp1 = client.post(
        "/api/auth/register",
        json={
            "full_name": "Alice",
            "email": "alice@example.com",
            "password": "Password123",
            "confirm_password": "Password123",
            "terms_accepted": True,
        },
    )
    assert resp1.status_code == 201
    assert resp1.get_json()["data"]["requires_email_verification"] is True

    # Duplicate registration -> 409
    resp2 = client.post(
        "/api/auth/register",
        json={
            "full_name": "Alice",
            "email": "alice@example.com",
            "password": "Password123",
            "confirm_password": "Password123",
            "terms_accepted": True,
        },
    )
    assert resp2.status_code == 409


def test_login_logout_forgot_and_reset_password(monkeypatch: pytest.MonkeyPatch) -> None:
    """Valid login, invalid login, forgot password, reset password, and logout work."""
    store: dict[str, list[dict[str, Any]]] = {}
    fake_client = _FakeSupabaseClient(store)

    def _sign_in(creds: dict[str, Any]) -> SimpleNamespace:
        if creds["email"] == "alice@example.com" and creds["password"] == "Password123":
            return SimpleNamespace(
                user=SimpleNamespace(
                    id="user-a",
                    email="alice@example.com",
                    user_metadata={"full_name": "Alice"},
                    email_confirmed_at="2026-12-08T00:00:00Z",
                ),
                session=SimpleNamespace(
                    access_token="token-a",
                    refresh_token="refresh-a",
                    expires_at=9999999999,
                ),
            )
        raise ValueError("Invalid login credentials")

    fake_client.auth.sign_in_with_password.side_effect = _sign_in
    fake_client.auth.get_user.side_effect = lambda tok: SimpleNamespace(
        user=SimpleNamespace(
            id="user-a",
            email="alice@example.com",
            user_metadata={"full_name": "Alice"},
            email_confirmed_at="2026-12-08T00:00:00Z",
        )
        if tok in {"token-a", "recovery-token"}
        else None
    )

    monkeypatch.setattr("app.auth.routes.get_supabase_anon_client", lambda: fake_client)
    monkeypatch.setattr("app.auth.security.get_supabase_anon_client", lambda: fake_client)
    monkeypatch.setattr("app.auth.routes.get_supabase_admin_client", lambda: None)

    client = create_app().test_client()

    # Invalid login -> 401
    bad_login = client.post(
        "/api/auth/login",
        json={"email": "alice@example.com", "password": "WrongPassword1"},
    )
    assert bad_login.status_code == 401

    # Valid login -> 200
    good_login = client.post(
        "/api/auth/login",
        json={"email": "alice@example.com", "password": "Password123"},
    )
    assert good_login.status_code == 200
    assert good_login.get_json()["data"]["access_token"] == "token-a"

    # Forgot password -> 200 generic
    forgot = client.post("/api/auth/forgot-password", json={"email": "alice@example.com"})
    assert forgot.status_code == 200

    # Reset password -> 200
    reset = client.post(
        "/api/auth/reset-password",
        json={
            "access_token": "recovery-token",
            "new_password": "NewPassword123",
            "confirm_password": "NewPassword123",
        },
    )
    assert reset.status_code == 200

    # Logout -> 200
    logout = client.post("/api/auth/logout", headers={"Authorization": "Bearer token-a"})
    assert logout.status_code == 200
    assert logout.get_json()["data"]["logged_out"] is True


def test_two_user_data_isolation(monkeypatch: pytest.MonkeyPatch) -> None:
    """User A and User B cannot view, modify, or delete each other's records."""
    store: dict[str, list[dict[str, Any]]] = {
        "analysis_history": [
            {
                "id": "rec-a-1",
                "user_id": "user-a",
                "agent_type": "jd_analyzer",
                "title": "Alice Private JD",
                "input_summary": "Confidential",
                "result_json": {"job_title": "Staff Engineer"},
                "created_at": "2026-12-08T00:00:00Z",
            },
            {
                "id": "rec-b-1",
                "user_id": "user-b",
                "agent_type": "jd_analyzer",
                "title": "Bob Private JD",
                "input_summary": "Confidential",
                "result_json": {"job_title": "Product Manager"},
                "created_at": "2026-12-08T00:00:00Z",
            },
        ],
        "profiles": [],
    }

    users = {
        "token-a": {"id": "user-a", "email": "alice@example.com", "full_name": "Alice", "email_confirmed": True},
        "token-b": {"id": "user-b", "email": "bob@example.com", "full_name": "Bob", "email_confirmed": True},
    }

    monkeypatch.setattr("app.auth.security.verify_access_token", lambda tok: users[tok])
    monkeypatch.setattr(
        "app.routes.get_supabase_user_client",
        lambda tok: _FakeSupabaseClient(store, users[tok]["id"]),
    )
    monkeypatch.setattr(
        "app.auth.routes.get_supabase_user_client",
        lambda tok: _FakeSupabaseClient(store, users[tok]["id"]),
    )

    client = create_app().test_client()

    # User A sees only User A's history
    hist_a = client.get("/api/history", headers={"Authorization": "Bearer token-a"}).get_json()["data"]
    assert [r["id"] for r in hist_a] == ["rec-a-1"]

    # User B sees only User B's history
    hist_b = client.get("/api/history", headers={"Authorization": "Bearer token-b"}).get_json()["data"]
    assert [r["id"] for r in hist_b] == ["rec-b-1"]

    # User B cannot delete User A's record -> 404
    del_attempt = client.delete("/api/history/rec-a-1", headers={"Authorization": "Bearer token-b"})
    assert del_attempt.status_code == 404
    assert any(r["id"] == "rec-a-1" for r in store["analysis_history"])

    # Profile update ignores any spoofed id in request body and uses verified token user_id
    upd = client.patch(
        "/api/auth/me",
        headers={"Authorization": "Bearer token-a"},
        json={"id": "user-b", "full_name": "Alice Updated", "company": "Acme", "role_title": "Lead"},
    )
    assert upd.status_code == 200
    assert upd.get_json()["data"]["id"] == "user-a"
