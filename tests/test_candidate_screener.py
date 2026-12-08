"""Automated tests for the HireFlow AI Candidate Screener agent and Flask API."""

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
from app.agents.candidate_screener import CandidateScreenerAgent, ScreeningResult
from app.agents.jd_analyzer import JobAnalysis
from app.agents.resume_parser import ParsedResume

SAMPLE_JD = "Python Backend Engineer, 3+ years, Python, Flask, MongoDB required. Docker preferred."
SAMPLE_RESUME = "Jane Doe. 4 years Python and Flask experience. Built MongoDB APIs."


def _make_mock_client(
    response_text: str | None = None,
    side_effect: Exception | None = None,
) -> MagicMock:
    """Create a mocked google.genai.Client returning controlled responses."""
    client = MagicMock()
    if side_effect is not None:
        client.models.generate_content.side_effect = side_effect
    else:
        client.models.generate_content.return_value = SimpleNamespace(text=response_text)
    return client


def _build_docx_bytes(text: str) -> bytes:
    """Create a valid in-memory DOCX document."""
    doc = Document()
    doc.add_paragraph(text)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


# ---------------------------------------------------------------------------
# Unit tests for CandidateScreenerAgent
# ---------------------------------------------------------------------------


def test_screener_evaluates_raw_text_inputs() -> None:
    """Raw JD and resume strings return a validated ScreeningResult."""
    expected = {
        "decision": "Shortlisted",
        "eligible": True,
        "experience_match": "Meets requirement (4 years vs 3+ years required)",
        "education_match": "Not stated in resume",
        "matched_mandatory_skills": ["Python", "Flask", "MongoDB"],
        "missing_mandatory_skills": [],
        "matched_preferred_skills": [],
        "strengths": ["4 years of Python and Flask backend API experience"],
        "gaps_or_concerns": ["Docker not mentioned"],
        "summary": "Candidate meets all mandatory technical and experience requirements.",
    }
    mock_client = _make_mock_client(json.dumps(expected))
    agent = CandidateScreenerAgent(api_key="test-key", client=mock_client)

    result = agent.screen(SAMPLE_JD, SAMPLE_RESUME)

    assert isinstance(result, ScreeningResult)
    assert result.decision == "shortlisted"
    assert result.eligible is True
    assert result.matched_mandatory_skills == ["Python", "Flask", "MongoDB"]
    assert result.missing_mandatory_skills == []
    assert result.gaps_or_concerns == ["Docker not mentioned"]


def test_screener_accepts_structured_pydantic_models() -> None:
    """Structured JobAnalysis and ParsedResume models serialize cleanly for screening."""
    expected = {
        "decision": "needs_review",
        "eligible": True,
        "experience_match": None,
        "education_match": None,
        "matched_mandatory_skills": ["Python", " ", "Flask"],
        "missing_mandatory_skills": ["MongoDB"],
        "matched_preferred_skills": None,
        "strengths": None,
        "gaps_or_concerns": ["Missing MongoDB experience"],
        "summary": "Partial match; verify MongoDB familiarity.",
    }
    mock_client = _make_mock_client(json.dumps(expected))
    agent = CandidateScreenerAgent(api_key="test-key", client=mock_client)

    jd = JobAnalysis(job_title="Backend Engineer", mandatory_skills=["Python", "Flask", "MongoDB"])
    resume = ParsedResume(full_name="Jane Doe", skills=["Python", "Flask"])

    result = agent.screen(jd, resume)

    assert result.decision == "needs_review"
    assert result.eligible is True
    assert result.experience_match == ""
    assert result.matched_mandatory_skills == ["Python", "Flask"]
    assert result.matched_preferred_skills == []
    assert result.strengths == []


@pytest.mark.parametrize(
    ("jd_val", "resume_val"),
    [
        ("", SAMPLE_RESUME),
        ("   ", SAMPLE_RESUME),
        ({}, SAMPLE_RESUME),
        (None, SAMPLE_RESUME),
        (123, SAMPLE_RESUME),
        (SAMPLE_JD, ""),
        (SAMPLE_JD, "   "),
        (SAMPLE_JD, {}),
        (SAMPLE_JD, None),
        (SAMPLE_JD, ["Python"]),
    ],
)
def test_screener_rejects_empty_or_invalid_inputs(jd_val: object, resume_val: object) -> None:
    """Empty or invalid JD/resume inputs raise InvalidInputError without calling Gemini."""
    mock_client = _make_mock_client("{}")
    agent = CandidateScreenerAgent(api_key="test-key", client=mock_client)

    with pytest.raises(InvalidInputError):
        agent.screen(jd_val, resume_val)  # type: ignore[arg-type]

    mock_client.models.generate_content.assert_not_called()


@pytest.mark.parametrize(
    "malformed_text",
    [
        "",
        None,
        "not json",
        '["list"]',
        json.dumps({"decision": "maybe", "eligible": True}),
        json.dumps({"decision": "shortlisted", "eligible": "yes"}),
        json.dumps({"decision": "rejected", "eligible": False, "strengths": "good"}),
    ],
)
def test_screener_raises_on_malformed_ai_responses(malformed_text: str | None) -> None:
    """Invalid JSON, invalid decision enum, or non-bool eligible raises MalformedResponseError."""
    mock_client = _make_mock_client(malformed_text)
    agent = CandidateScreenerAgent(api_key="test-key", client=mock_client)

    with pytest.raises(MalformedResponseError):
        agent.screen(SAMPLE_JD, SAMPLE_RESUME)


def test_screener_handles_missing_key_and_api_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Missing API key raises ConfigurationError and Gemini APIError raises AIServiceError."""
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    unconfigured = CandidateScreenerAgent(api_key=None)
    with pytest.raises(ConfigurationError):
        unconfigured.screen(SAMPLE_JD, SAMPLE_RESUME)

    api_err = genai_errors.APIError(code=503, response_json={"error": {"message": "Unavailable"}})
    failing = CandidateScreenerAgent(
        api_key="secret-key",
        client=_make_mock_client(side_effect=api_err),
    )
    with pytest.raises(AIServiceError) as exc_info:
        failing.screen(SAMPLE_JD, SAMPLE_RESUME)
    assert "secret-key" not in str(exc_info.value)


# ---------------------------------------------------------------------------
# Integration tests for /api/screen-candidate and UI tab
# ---------------------------------------------------------------------------


def test_ui_includes_candidate_screener_tab() -> None:
    """GET / includes the Agent 03 Candidate Screener tab and endpoint."""
    app = create_app(
        screener=CandidateScreenerAgent(api_key="", client=_make_mock_client("{}")),
    )
    response = app.test_client().get("/")

    assert response.status_code == 200
    assert b"03: Screener" in response.data
    assert b"/api/screen-candidate" in response.data


def test_api_screen_candidate_json_and_structured_success() -> None:
    """POST /api/screen-candidate works with string or structured JSON payloads."""
    mock_payload = {
        "decision": "shortlisted",
        "eligible": True,
        "experience_match": "Meets 3+ years requirement",
        "education_match": "B.Tech CS matches requirement",
        "matched_mandatory_skills": ["Python", "Flask"],
        "missing_mandatory_skills": [],
        "matched_preferred_skills": ["Docker"],
        "strengths": ["Strong Flask API experience"],
        "gaps_or_concerns": [],
        "summary": "Strong fit for the backend engineer role.",
    }
    mock_client = _make_mock_client(json.dumps(mock_payload))
    app = create_app(screener=CandidateScreenerAgent(api_key="test-key", client=mock_client))
    test_client = app.test_client()

    # Raw text strings
    resp_text = test_client.post(
        "/api/screen-candidate",
        json={"job_description": SAMPLE_JD, "resume": SAMPLE_RESUME},
    )
    assert resp_text.status_code == 200
    assert resp_text.get_json() == {"success": True, "data": mock_payload}

    # Structured objects from Agents 01 & 02
    resp_obj = test_client.post(
        "/api/screen-candidate",
        json={
            "job_description": {"job_title": "Backend Engineer", "mandatory_skills": ["Python"]},
            "resume": {"full_name": "Jane Doe", "skills": ["Python", "Flask"]},
        },
    )
    assert resp_obj.status_code == 200
    assert resp_obj.get_json()["data"]["decision"] == "shortlisted"


def test_api_screen_candidate_multipart_file_upload_success() -> None:
    """POST /api/screen-candidate accepts multipart job_description + resume file."""
    mock_payload = {
        "decision": "rejected",
        "eligible": False,
        "experience_match": "Insufficient",
        "education_match": "",
        "matched_mandatory_skills": [],
        "missing_mandatory_skills": ["Python"],
        "matched_preferred_skills": [],
        "strengths": [],
        "gaps_or_concerns": ["Missing required Python skills"],
        "summary": "Does not meet mandatory technical skills.",
    }
    mock_client = _make_mock_client(json.dumps(mock_payload))
    app = create_app(screener=CandidateScreenerAgent(api_key="test-key", client=mock_client))
    test_client = app.test_client()

    docx_bytes = _build_docx_bytes("Candidate with Excel experience only.")
    resp = test_client.post(
        "/api/screen-candidate",
        data={
            "job_description": SAMPLE_JD,
            "file": (io.BytesIO(docx_bytes), "candidate.docx"),
        },
        content_type="multipart/form-data",
    )

    assert resp.status_code == 200
    assert resp.get_json()["data"]["decision"] == "rejected"


def test_api_screen_candidate_validation_and_error_cases(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """POST /api/screen-candidate validates inputs and returns proper HTTP status codes."""
    app = create_app(
        screener=CandidateScreenerAgent(api_key="test-key", client=_make_mock_client("{}")),
    )
    test_client = app.test_client()

    assert test_client.post("/api/screen-candidate", json={"job_description": SAMPLE_JD}).status_code == 400
    assert test_client.post("/api/screen-candidate", json={"resume": SAMPLE_RESUME}).status_code == 400
    assert (
        test_client.post(
            "/api/screen-candidate",
            json={"job_description": "  ", "resume": SAMPLE_RESUME},
        ).status_code
        == 400
    )
    assert (
        test_client.post(
            "/api/screen-candidate",
            json={"job_description": SAMPLE_JD, "resume": {}},
        ).status_code
        == 400
    )
    assert (
        test_client.post(
            "/api/screen-candidate",
            data={"job_description": SAMPLE_JD, "file": (io.BytesIO(b"x"), "bad.exe")},
            content_type="multipart/form-data",
        ).status_code
        == 400
    )
    assert (
        test_client.post(
            "/api/screen-candidate",
            data="plain-text",
            content_type="text/plain",
        ).status_code
        == 415
    )

    # Unconfigured API key -> 503
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    app_no_key = create_app(screener=CandidateScreenerAgent(api_key=None))
    assert (
        app_no_key.test_client()
        .post("/api/screen-candidate", json={"job_description": SAMPLE_JD, "resume": SAMPLE_RESUME})
        .status_code
        == 503
    )

    # Upstream failure -> 502 without leaking secret
    secret = "AIzaSy-DO-NOT-LEAK"
    app_fail = create_app(
        screener=CandidateScreenerAgent(
            api_key=secret,
            client=_make_mock_client(side_effect=RuntimeError(f"Failure with {secret}")),
        )
    )
    fail_resp = app_fail.test_client().post(
        "/api/screen-candidate",
        json={"job_description": SAMPLE_JD, "resume": SAMPLE_RESUME},
    )
    assert fail_resp.status_code == 502
    assert secret not in fail_resp.get_data(as_text=True)
