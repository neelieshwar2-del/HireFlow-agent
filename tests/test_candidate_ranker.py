"""Automated tests for the HireFlow AI Candidate Ranker agent and Flask API."""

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
from app.agents.candidate_ranker import (
    MAX_CANDIDATES_PER_BATCH,
    CandidateInput,
    CandidateRankerAgent,
    RankingResult,
)
from app.agents.candidate_screener import ScreeningResult
from app.agents.jd_analyzer import JobAnalysis
from app.agents.resume_parser import ParsedResume

SAMPLE_JD = "Backend Engineer: 3+ years Python, Flask, MongoDB. Docker preferred."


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
# Unit tests for CandidateRankerAgent
# ---------------------------------------------------------------------------


def test_ranker_scores_and_sorts_deterministically() -> None:
    """Candidates are deterministically ranked by overall_score descending."""
    # Deliberately return candidates out of score order from the mock LLM
    mock_payload = {
        "ranked_candidates": [
            {
                "rank": 1,
                "candidate_id": "Alex",
                "overall_score": 62,
                "skills_score": 60,
                "experience_score": 65,
                "education_score": 70,
                "recommendation": "Consider",
                "key_highlights": ["Python basics"],
                "deductions": ["No MongoDB"],
                "rationale": "Partial skills match.",
            },
            {
                "rank": 2,
                "candidate_id": "Jane Doe",
                "overall_score": 91,
                "skills_score": 95,
                "experience_score": 88,
                "education_score": 90,
                "recommendation": "strong_hire",
                "key_highlights": ["Python, Flask, MongoDB", "Docker"],
                "deductions": None,
                "rationale": "Strong match across all requirements.",
            },
        ],
        "top_candidate": "Alex",
        "comparison_summary": "Jane Doe is the strongest overall fit.",
    }
    mock_client = _make_mock_client(json.dumps(mock_payload))
    agent = CandidateRankerAgent(api_key="test-key", client=mock_client)

    result = agent.rank(
        SAMPLE_JD,
        [
            CandidateInput(candidate_id="Alex", resume="Alex - 1 year Python."),
            CandidateInput(candidate_id="Jane Doe", resume="Jane - 4 years Python, Flask, MongoDB, Docker."),
        ],
    )

    assert isinstance(result, RankingResult)
    assert result.top_candidate == "Jane Doe"
    assert [c.candidate_id for c in result.ranked_candidates] == ["Jane Doe", "Alex"]
    assert [c.rank for c in result.ranked_candidates] == [1, 2]
    assert result.ranked_candidates[0].recommendation == "strong_hire"
    assert result.ranked_candidates[0].deductions == []
    assert result.ranked_candidates[1].recommendation == "consider"


def test_ranker_accepts_pydantic_models_and_screening() -> None:
    """Ranker accepts JobAnalysis, ParsedResume, and optional ScreeningResult models."""
    mock_payload = {
        "ranked_candidates": [
            {
                "rank": 1,
                "candidate_id": "Jane Doe",
                "overall_score": 88,
                "skills_score": 90,
                "experience_score": 85,
                "education_score": 80,
                "recommendation": "strong_hire",
                "key_highlights": ["Meets mandatory stack"],
                "deductions": [],
                "rationale": "Well aligned.",
            }
        ],
        "top_candidate": "",
        "comparison_summary": None,
    }
    mock_client = _make_mock_client(json.dumps(mock_payload))
    agent = CandidateRankerAgent(api_key="test-key", client=mock_client)

    jd = JobAnalysis(job_title="Backend Engineer", mandatory_skills=["Python", "Flask"])
    resume = ParsedResume(full_name="Jane Doe", skills=["Python", "Flask"])
    screening = ScreeningResult(decision="shortlisted", eligible=True)

    result = agent.rank(jd, [CandidateInput(resume=resume, screening=screening)])

    assert result.top_candidate == "Jane Doe"
    assert result.comparison_summary == ""
    assert result.ranked_candidates[0].overall_score == 88


@pytest.mark.parametrize(
    ("jd_val", "candidates_val"),
    [
        ("", ["Resume text"]),
        ("   ", ["Resume text"]),
        ({}, ["Resume text"]),
        (SAMPLE_JD, []),
        (SAMPLE_JD, None),
        (SAMPLE_JD, [""]),
        (SAMPLE_JD, [{}]),
        (SAMPLE_JD, [{"candidate_id": 123, "resume": "text"}]),
        (SAMPLE_JD, ["Resume"] * (MAX_CANDIDATES_PER_BATCH + 1)),
    ],
)
def test_ranker_rejects_invalid_inputs(jd_val: object, candidates_val: object) -> None:
    """Invalid JD or candidate lists raise InvalidInputError without calling Gemini."""
    mock_client = _make_mock_client("{}")
    agent = CandidateRankerAgent(api_key="test-key", client=mock_client)

    with pytest.raises(InvalidInputError):
        agent.rank(jd_val, candidates_val)  # type: ignore[arg-type]

    mock_client.models.generate_content.assert_not_called()


@pytest.mark.parametrize(
    "malformed_text",
    [
        "",
        None,
        "not json",
        json.dumps({"ranked_candidates": []}),
        json.dumps(
            {
                "ranked_candidates": [
                    {
                        "candidate_id": "Jane",
                        "overall_score": 150,
                        "skills_score": 80,
                        "experience_score": 80,
                        "education_score": 80,
                        "recommendation": "strong_hire",
                    }
                ]
            }
        ),
        json.dumps(
            {
                "ranked_candidates": [
                    {
                        "candidate_id": "Jane",
                        "overall_score": True,
                        "skills_score": 80,
                        "experience_score": 80,
                        "education_score": 80,
                        "recommendation": "strong_hire",
                    }
                ]
            }
        ),
        json.dumps(
            {
                "ranked_candidates": [
                    {
                        "candidate_id": "Jane",
                        "overall_score": 80,
                        "skills_score": 80,
                        "experience_score": 80,
                        "education_score": 80,
                        "recommendation": "unknown_tier",
                    }
                ]
            }
        ),
    ],
)
def test_ranker_raises_on_malformed_ai_responses(malformed_text: str | None) -> None:
    """Malformed scores, empty lists, or invalid tiers raise MalformedResponseError."""
    mock_client = _make_mock_client(malformed_text)
    agent = CandidateRankerAgent(api_key="test-key", client=mock_client)

    with pytest.raises(MalformedResponseError):
        agent.rank(SAMPLE_JD, ["Jane Doe - Python Developer"])


def test_ranker_handles_missing_key_and_api_error(monkeypatch: pytest.MonkeyPatch) -> None:
    """Missing API key raises ConfigurationError and APIError raises AIServiceError."""
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    unconfigured = CandidateRankerAgent(api_key=None)
    with pytest.raises(ConfigurationError):
        unconfigured.rank(SAMPLE_JD, ["Jane Doe"])

    api_err = genai_errors.APIError(code=500, response_json={"error": {"message": "Failure"}})
    failing = CandidateRankerAgent(
        api_key="secret-key",
        client=_make_mock_client(side_effect=api_err),
    )
    with pytest.raises(AIServiceError) as exc_info:
        failing.rank(SAMPLE_JD, ["Jane Doe"])
    assert "secret-key" not in str(exc_info.value)


# ---------------------------------------------------------------------------
# Integration tests for /api/rank-candidates and UI tab
# ---------------------------------------------------------------------------


def test_ui_includes_ranker_tab() -> None:
    """GET / serves the Agent 04 Scorer & Ranker tab."""
    app = create_app(
        ranker=CandidateRankerAgent(api_key="", client=_make_mock_client("{}")),
    )
    response = app.test_client().get("/")

    assert response.status_code == 200
    assert b"04: Ranker" in response.data
    assert b"/api/rank-candidates" in response.data


def test_api_rank_candidates_json_success() -> None:
    """POST /api/rank-candidates scores and ranks JSON candidates."""
    mock_payload = {
        "ranked_candidates": [
            {
                "rank": 1,
                "candidate_id": "Jane Doe",
                "overall_score": 90,
                "skills_score": 92,
                "experience_score": 88,
                "education_score": 85,
                "recommendation": "strong_hire",
                "key_highlights": ["Python, Flask, MongoDB"],
                "deductions": [],
                "rationale": "Strong match.",
            }
        ],
        "top_candidate": "Jane Doe",
        "comparison_summary": "Top candidate.",
    }
    mock_client = _make_mock_client(json.dumps(mock_payload))
    app = create_app(ranker=CandidateRankerAgent(api_key="test-key", client=mock_client))
    test_client = app.test_client()

    resp = test_client.post(
        "/api/rank-candidates",
        json={
            "job_description": SAMPLE_JD,
            "candidates": [
                {"candidate_id": "Jane Doe", "resume": "4 years Python, Flask, MongoDB."}
            ],
        },
    )

    assert resp.status_code == 200
    body = resp.get_json()
    assert body["success"] is True
    assert body["data"]["top_candidate"] == "Jane Doe"
    assert body["data"]["ranked_candidates"][0]["overall_score"] == 90


def test_api_rank_candidates_multipart_files_success() -> None:
    """POST /api/rank-candidates accepts multiple uploaded resume files."""
    mock_payload = {
        "ranked_candidates": [
            {
                "rank": 1,
                "candidate_id": "alice",
                "overall_score": 85,
                "skills_score": 85,
                "experience_score": 85,
                "education_score": 80,
                "recommendation": "strong_hire",
                "key_highlights": ["Python"],
                "deductions": [],
                "rationale": "Good fit.",
            },
            {
                "rank": 2,
                "candidate_id": "bob",
                "overall_score": 55,
                "skills_score": 50,
                "experience_score": 60,
                "education_score": 70,
                "recommendation": "weak_fit",
                "key_highlights": [],
                "deductions": ["Missing Flask"],
                "rationale": "Weak fit.",
            },
        ],
        "top_candidate": "alice",
        "comparison_summary": "Alice leads.",
    }
    mock_client = _make_mock_client(json.dumps(mock_payload))
    app = create_app(ranker=CandidateRankerAgent(api_key="test-key", client=mock_client))
    test_client = app.test_client()

    resp = test_client.post(
        "/api/rank-candidates",
        data={
            "job_description": SAMPLE_JD,
            "files": [
                (io.BytesIO(_build_docx_bytes("Alice - Python Flask MongoDB")), "alice.docx"),
                (io.BytesIO(_build_docx_bytes("Bob - Excel")), "bob.docx"),
            ],
        },
        content_type="multipart/form-data",
    )

    assert resp.status_code == 200
    data = resp.get_json()["data"]
    assert data["top_candidate"] == "alice"
    assert len(data["ranked_candidates"]) == 2


def test_api_rank_candidates_validation_and_error_cases(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """POST /api/rank-candidates handles 400, 415, 502, and 503 appropriately."""
    app = create_app(
        ranker=CandidateRankerAgent(api_key="test-key", client=_make_mock_client("{}")),
    )
    test_client = app.test_client()

    assert test_client.post("/api/rank-candidates", json={"candidates": ["A"]}).status_code == 400
    assert test_client.post("/api/rank-candidates", json={"job_description": SAMPLE_JD}).status_code == 400
    assert (
        test_client.post(
            "/api/rank-candidates",
            json={"job_description": SAMPLE_JD, "candidates": []},
        ).status_code
        == 400
    )
    assert (
        test_client.post(
            "/api/rank-candidates",
            data={"job_description": SAMPLE_JD},
            content_type="multipart/form-data",
        ).status_code
        == 400
    )
    assert (
        test_client.post(
            "/api/rank-candidates",
            data="raw",
            content_type="text/plain",
        ).status_code
        == 415
    )

    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    app_no_key = create_app(ranker=CandidateRankerAgent(api_key=None))
    assert (
        app_no_key.test_client()
        .post("/api/rank-candidates", json={"job_description": SAMPLE_JD, "candidates": ["Jane"]})
        .status_code
        == 503
    )

    secret = "AIzaSy-RANKER-SECRET"
    app_fail = create_app(
        ranker=CandidateRankerAgent(
            api_key=secret,
            client=_make_mock_client(side_effect=RuntimeError(f"Leak check {secret}")),
        )
    )
    fail_resp = app_fail.test_client().post(
        "/api/rank-candidates",
        json={"job_description": SAMPLE_JD, "candidates": ["Jane"]},
    )
    assert fail_resp.status_code == 502
    assert secret not in fail_resp.get_data(as_text=True)
