"""Automated tests for Agent 06 (Recruitment Communication) and its API endpoint."""

from __future__ import annotations

import json
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from google.genai import errors as genai_errors

from app import create_app
from app.agents.base import (
    AIServiceError,
    ConfigurationError,
    InvalidInputError,
    MalformedResponseError,
)
from app.agents.communication_agent import CommunicationAgent, RecruitmentEmail

SAMPLE_JD = "Backend Engineer at TechNova Solutions."
SAMPLE_CANDIDATE = "Jane Doe (jane@example.com) - Python & Flask Developer."


def _make_mock_client(
    response_text: str | None = None,
    side_effect: Exception | None = None,
) -> MagicMock:
    client = MagicMock()
    if side_effect is not None:
        client.models.generate_content.side_effect = side_effect
    else:
        client.models.generate_content.return_value = SimpleNamespace(text=response_text)
    return client


def test_communication_agent_drafts_valid_email() -> None:
    """Valid inputs produce a validated RecruitmentEmail."""
    payload = {
        "message_type": "interview_invitation",
        "recipient_name": "Jane Doe",
        "recipient_email": "jane@example.com",
        "subject": "Interview Invitation — Backend Engineer at TechNova Solutions",
        "body": "Hi Jane,\n\nWe would like to invite you for an interview.\n\nBest,\nHireFlow Team",
        "call_to_action": "Please share your availability.",
        "key_points_included": ["Role title", "Next step invitation"],
    }
    agent = CommunicationAgent(api_key="test-key", client=_make_mock_client(json.dumps(payload)))

    email = agent.draft(
        message_type="Interview_Invitation",
        job_description=SAMPLE_JD,
        candidate=SAMPLE_CANDIDATE,
        tone="Warm",
        custom_notes="Tuesday 11 AM IST",
    )

    assert isinstance(email, RecruitmentEmail)
    assert email.message_type == "interview_invitation"
    assert email.recipient_name == "Jane Doe"
    assert email.recipient_email == "jane@example.com"
    assert "Backend Engineer" in email.subject


@pytest.mark.parametrize(
    ("msg_type", "tone", "jd", "cand", "notes"),
    [
        ("invalid_type", "professional", SAMPLE_JD, SAMPLE_CANDIDATE, None),
        ("rejection", "angry", SAMPLE_JD, SAMPLE_CANDIDATE, None),
        ("rejection", "professional", "", SAMPLE_CANDIDATE, None),
        ("rejection", "professional", SAMPLE_JD, "", None),
        ("rejection", "professional", SAMPLE_JD, SAMPLE_CANDIDATE, 123),
    ],
)
def test_communication_agent_rejects_invalid_inputs(
    msg_type: str,
    tone: str,
    jd: object,
    cand: object,
    notes: object,
) -> None:
    """Invalid message_type, tone, JD, candidate, or notes raises InvalidInputError."""
    mock_client = _make_mock_client("{}")
    agent = CommunicationAgent(api_key="test-key", client=mock_client)

    with pytest.raises(InvalidInputError):
        agent.draft(msg_type, jd, cand, tone=tone, custom_notes=notes)  # type: ignore[arg-type]

    mock_client.models.generate_content.assert_not_called()


@pytest.mark.parametrize(
    "malformed",
    [
        "",
        None,
        "not json",
        json.dumps({"message_type": "rejection", "subject": "", "body": "Hi"}),
        json.dumps({"message_type": "rejection", "subject": "Update", "body": ""}),
    ],
)
def test_communication_agent_raises_on_malformed_response(malformed: str | None) -> None:
    """Empty subject/body or invalid JSON raises MalformedResponseError."""
    agent = CommunicationAgent(api_key="test-key", client=_make_mock_client(malformed))
    with pytest.raises(MalformedResponseError):
        agent.draft("rejection", SAMPLE_JD, SAMPLE_CANDIDATE)


def test_communication_agent_missing_key_and_api_error(monkeypatch: pytest.MonkeyPatch) -> None:
    """Missing key raises ConfigurationError and APIError raises AIServiceError."""
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    with pytest.raises(ConfigurationError):
        CommunicationAgent(api_key=None).draft("rejection", SAMPLE_JD, SAMPLE_CANDIDATE)

    err = genai_errors.APIError(code=500, response_json={"error": {"message": "Down"}})
    agent = CommunicationAgent(api_key="secret", client=_make_mock_client(side_effect=err))
    with pytest.raises(AIServiceError) as exc_info:
        agent.draft("rejection", SAMPLE_JD, SAMPLE_CANDIDATE)
    assert "secret" not in str(exc_info.value)


def test_api_draft_communication_endpoints() -> None:
    """POST /api/draft-communication validates inputs and returns structured email."""
    mock_payload = {
        "message_type": "rejection",
        "recipient_name": "Jane Doe",
        "recipient_email": "jane@example.com",
        "subject": "Application Update — Backend Engineer",
        "body": "Thank you for applying.",
        "call_to_action": "",
        "key_points_included": ["Application status"],
    }
    agent = CommunicationAgent(api_key="test-key", client=_make_mock_client(json.dumps(mock_payload)))
    app = create_app(communication_agent=agent)
    client = app.test_client()

    resp = client.post(
        "/api/draft-communication",
        json={
            "message_type": "rejection",
            "job_description": SAMPLE_JD,
            "candidate": SAMPLE_CANDIDATE,
        },
    )
    assert resp.status_code == 200
    assert resp.get_json()["data"]["message_type"] == "rejection"

    assert client.post("/api/draft-communication", json={"message_type": "rejection"}).status_code == 400
    assert client.post("/api/draft-communication", data="x", content_type="text/plain").status_code == 415
