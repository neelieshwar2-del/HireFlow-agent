"""Automated tests for Agent 05 (Interview Question Generator) and its API endpoint."""

from __future__ import annotations

import io
import json
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from docx import Document
from google.genai import errors as genai_errors

from app import create_app
from app.agents.base import (
    AIServiceError,
    ConfigurationError,
    InvalidInputError,
    MalformedResponseError,
)
from app.agents.interview_generator import (
    MAX_QUESTION_COUNT,
    InterviewGeneratorAgent,
    InterviewPlan,
)

SAMPLE_JD = "Backend Python Engineer: Flask, MongoDB, REST APIs, Docker."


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


def _build_docx_bytes(text: str) -> bytes:
    doc = Document()
    doc.add_paragraph(text)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def test_interview_generator_valid_plan() -> None:
    """Valid inputs return a populated InterviewPlan."""
    payload = {
        "role_title": "Backend Python Engineer",
        "candidate_name": "Jane Doe",
        "interview_focus": ["Flask APIs", "MongoDB"],
        "questions": [
            {
                "category": "Technical",
                "difficulty": "Medium",
                "question": "How do you structure Flask blueprints for modularity?",
                "skill_targeted": "Flask",
                "expected_good_answer": "Separates blueprints, services, and error handlers.",
                "follow_up_question": "How do you handle validation errors across blueprints?",
            }
        ],
        "evaluation_rubric": ["Clarity on API design", "Hands-on MongoDB indexing knowledge"],
    }
    agent = InterviewGeneratorAgent(api_key="test-key", client=_make_mock_client(json.dumps(payload)))

    result = agent.generate(
        job_description=SAMPLE_JD,
        resume="Jane Doe - Python, Flask",
        focus_areas=["Flask", "MongoDB"],
        question_count=1,
    )

    assert isinstance(result, InterviewPlan)
    assert result.role_title == "Backend Python Engineer"
    assert result.questions[0].category == "technical"
    assert result.questions[0].difficulty == "medium"


@pytest.mark.parametrize(
    ("jd", "count", "focus"),
    [
        ("", 5, None),
        ("   ", 5, None),
        ({}, 5, None),
        (SAMPLE_JD, 0, None),
        (SAMPLE_JD, MAX_QUESTION_COUNT + 1, None),
        (SAMPLE_JD, True, None),
        (SAMPLE_JD, "5", None),
        (SAMPLE_JD, 5, 123),
    ],
)
def test_interview_generator_rejects_invalid_inputs(
    jd: object,
    count: object,
    focus: object,
) -> None:
    """Invalid JD, question_count, or focus_areas raises InvalidInputError."""
    mock_client = _make_mock_client("{}")
    agent = InterviewGeneratorAgent(api_key="test-key", client=mock_client)

    with pytest.raises(InvalidInputError):
        agent.generate(jd, question_count=count, focus_areas=focus)  # type: ignore[arg-type]

    mock_client.models.generate_content.assert_not_called()


@pytest.mark.parametrize(
    "malformed",
    [
        "",
        None,
        "not json",
        json.dumps({"questions": []}),
        json.dumps({"questions": [{"category": "unknown", "difficulty": "easy", "question": "Q?"}]}),
        json.dumps({"questions": [{"category": "technical", "difficulty": "extreme", "question": "Q?"}]}),
        json.dumps({"questions": [{"category": "technical", "difficulty": "easy", "question": ""}]}),
    ],
)
def test_interview_generator_raises_on_malformed_ai_responses(malformed: str | None) -> None:
    """Malformed AI question responses raise MalformedResponseError."""
    agent = InterviewGeneratorAgent(api_key="test-key", client=_make_mock_client(malformed))
    with pytest.raises(MalformedResponseError):
        agent.generate(SAMPLE_JD)


def test_interview_generator_missing_key_and_api_error(monkeypatch: pytest.MonkeyPatch) -> None:
    """Missing key raises ConfigurationError and APIError raises AIServiceError."""
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    with pytest.raises(ConfigurationError):
        InterviewGeneratorAgent(api_key=None).generate(SAMPLE_JD)

    err = genai_errors.APIError(code=503, response_json={"error": {"message": "Down"}})
    agent = InterviewGeneratorAgent(api_key="secret", client=_make_mock_client(side_effect=err))
    with pytest.raises(AIServiceError) as exc_info:
        agent.generate(SAMPLE_JD)
    assert "secret" not in str(exc_info.value)


def test_api_generate_questions_json_and_multipart() -> None:
    """POST /api/generate-questions works for JSON and multipart resume upload."""
    mock_payload = {
        "role_title": "Backend Engineer",
        "candidate_name": "",
        "interview_focus": ["Python"],
        "questions": [
            {
                "category": "technical",
                "difficulty": "medium",
                "question": "Explain Python generators.",
                "skill_targeted": "Python",
                "expected_good_answer": "Lazy iteration with yield.",
                "follow_up_question": "When would you use async generators?",
            }
        ],
        "evaluation_rubric": ["Accuracy"],
    }
    agent = InterviewGeneratorAgent(api_key="test-key", client=_make_mock_client(json.dumps(mock_payload)))
    app = create_app(interview_generator=agent)
    client = app.test_client()

    resp_json = client.post(
        "/api/generate-questions",
        json={"job_description": SAMPLE_JD, "question_count": 1},
    )
    assert resp_json.status_code == 200
    assert resp_json.get_json()["data"]["questions"][0]["skill_targeted"] == "Python"

    resp_mp = client.post(
        "/api/generate-questions",
        data={
            "job_description": SAMPLE_JD,
            "file": (io.BytesIO(_build_docx_bytes("Jane Doe - Python")), "jane.docx"),
            "question_count": "1",
        },
        content_type="multipart/form-data",
    )
    assert resp_mp.status_code == 200

    assert client.post("/api/generate-questions", json={}).status_code == 400
    assert (
        client.post(
            "/api/generate-questions",
            data={"job_description": SAMPLE_JD, "question_count": "abc"},
            content_type="multipart/form-data",
        ).status_code
        == 400
    )
    assert client.post("/api/generate-questions", data="x", content_type="text/plain").status_code == 415
