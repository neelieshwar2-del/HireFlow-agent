"""Automated tests for the HireFlow AI JD Analyzer agent and Flask API."""

from __future__ import annotations

import json
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from google.genai import errors as genai_errors

from app import create_app
from app.agents.jd_analyzer import (
    AIServiceError,
    ConfigurationError,
    InvalidInputError,
    JDAnalyzerAgent,
    JobAnalysis,
    MalformedResponseError,
)

SAMPLE_JD = """
Senior Python Backend Engineer (Full-Time, Remote - India)
We are looking for a Senior Python Backend Engineer with 4+ years of experience.

Responsibilities:
- Design and maintain scalable REST APIs using Flask and Python.
- Integrate LLM-powered agents with Pydantic validation.

Mandatory Skills:
- Python 3.10+
- Flask
- MongoDB

Preferred Skills:
- Docker
- LangGraph

Education:
- Bachelor's degree in Computer Science or equivalent.

Additional Requirements:
- Strong communication skills for remote collaboration.
""".strip()


def _make_mock_client(response_text: str | None = None, side_effect: Exception | None = None) -> MagicMock:
    """Create a mocked google.genai.Client returning controlled responses."""
    client = MagicMock()
    if side_effect is not None:
        client.models.generate_content.side_effect = side_effect
    else:
        client.models.generate_content.return_value = SimpleNamespace(text=response_text)
    return client


# ---------------------------------------------------------------------------
# Unit tests for JDAnalyzerAgent
# ---------------------------------------------------------------------------


def test_agent_analyzes_valid_job_description() -> None:
    """Valid JD returns a fully populated, validated JobAnalysis object."""
    expected_payload = {
        "job_title": "Senior Python Backend Engineer",
        "experience": "4+ years",
        "mandatory_skills": ["Python 3.10+", "Flask", "MongoDB"],
        "preferred_skills": ["Docker", "LangGraph"],
        "responsibilities": [
            "Design and maintain scalable REST APIs using Flask and Python.",
            "Integrate LLM-powered agents with Pydantic validation.",
        ],
        "education": "Bachelor's degree in Computer Science or equivalent",
        "employment_type": "Full-Time",
        "location": "Remote - India",
        "additional_requirements": ["Strong communication skills for remote collaboration"],
    }
    mock_client = _make_mock_client(json.dumps(expected_payload))
    agent = JDAnalyzerAgent(api_key="test-key", client=mock_client)

    result = agent.analyze(SAMPLE_JD)

    assert isinstance(result, JobAnalysis)
    assert result.job_title == "Senior Python Backend Engineer"
    assert result.experience == "4+ years"
    assert result.mandatory_skills == ["Python 3.10+", "Flask", "MongoDB"]
    assert result.preferred_skills == ["Docker", "LangGraph"]
    assert len(result.responsibilities) == 2
    assert result.education == "Bachelor's degree in Computer Science or equivalent"
    assert result.employment_type == "Full-Time"
    assert result.location == "Remote - India"
    assert result.additional_requirements == ["Strong communication skills for remote collaboration"]
    mock_client.models.generate_content.assert_called_once()


def test_agent_handles_missing_and_null_extracted_fields() -> None:
    """Omitted or null fields normalize cleanly to empty strings or empty lists."""
    partial_payload = {
        "job_title": "Data Analyst",
        "experience": None,
        "mandatory_skills": ["SQL", "  ", "Python"],
        "preferred_skills": None,
        # responsibilities omitted
        "education": None,
        "employment_type": "",
        "location": None,
        # additional_requirements omitted
    }
    mock_client = _make_mock_client(json.dumps(partial_payload))
    agent = JDAnalyzerAgent(api_key="test-key", client=mock_client)

    result = agent.analyze("Looking for a Data Analyst proficient in SQL and Python.")

    assert result.job_title == "Data Analyst"
    assert result.experience == ""
    assert result.mandatory_skills == ["SQL", "Python"]
    assert result.preferred_skills == []
    assert result.responsibilities == []
    assert result.education == ""
    assert result.employment_type == ""
    assert result.location == ""
    assert result.additional_requirements == []


def test_agent_strips_markdown_json_fences() -> None:
    """JSON wrapped in markdown code fences is still parsed cleanly."""
    payload = {"job_title": "ML Engineer", "mandatory_skills": ["PyTorch"]}
    fenced_text = f"```json\n{json.dumps(payload)}\n```"
    mock_client = _make_mock_client(fenced_text)
    agent = JDAnalyzerAgent(api_key="test-key", client=mock_client)

    result = agent.analyze("ML Engineer with PyTorch experience.")

    assert result.job_title == "ML Engineer"
    assert result.mandatory_skills == ["PyTorch"]


@pytest.mark.parametrize("bad_input", ["", "   ", "\n\t"])
def test_agent_rejects_empty_input(bad_input: str) -> None:
    """Empty or whitespace-only job descriptions raise InvalidInputError."""
    mock_client = _make_mock_client("{}")
    agent = JDAnalyzerAgent(api_key="test-key", client=mock_client)

    with pytest.raises(InvalidInputError):
        agent.analyze(bad_input)

    mock_client.models.generate_content.assert_not_called()


@pytest.mark.parametrize("invalid_type", [None, 123, ["Python"], {"text": "JD"}])
def test_agent_rejects_invalid_input_types(invalid_type: object) -> None:
    """Non-string job descriptions raise InvalidInputError."""
    mock_client = _make_mock_client("{}")
    agent = JDAnalyzerAgent(api_key="test-key", client=mock_client)

    with pytest.raises(InvalidInputError):
        agent.analyze(invalid_type)  # type: ignore[arg-type]

    mock_client.models.generate_content.assert_not_called()


@pytest.mark.parametrize(
    "malformed_text",
    [
        "",
        "   ",
        None,
        "not valid json at all",
        '["list", "instead", "of", "object"]',
        json.dumps({"job_title": 12345}),
        json.dumps({"mandatory_skills": "Python"}),
    ],
)
def test_agent_raises_on_malformed_ai_responses(malformed_text: str | None) -> None:
    """Empty, invalid JSON, or schema-incompatible AI responses raise MalformedResponseError."""
    mock_client = _make_mock_client(malformed_text)
    agent = JDAnalyzerAgent(api_key="test-key", client=mock_client)

    with pytest.raises(MalformedResponseError):
        agent.analyze(SAMPLE_JD)


def test_agent_raises_configuration_error_when_api_key_missing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Missing GEMINI_API_KEY raises ConfigurationError without leaking details."""
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    agent = JDAnalyzerAgent(api_key=None)

    with pytest.raises(ConfigurationError):
        agent.analyze(SAMPLE_JD)


def test_agent_handles_gemini_api_error() -> None:
    """google.genai.errors.APIError is wrapped in AIServiceError."""
    api_err = genai_errors.APIError(
        code=503,
        response_json={"error": {"message": "Upstream service overloaded"}},
    )
    mock_client = _make_mock_client(side_effect=api_err)
    agent = JDAnalyzerAgent(api_key="secret-api-key", client=mock_client, retry_delays=(0.0, 0.0))

    with pytest.raises(AIServiceError) as exc_info:
        agent.analyze(SAMPLE_JD)

    assert "secret-api-key" not in str(exc_info.value)
    assert "HTTP 503" in str(exc_info.value)
    assert mock_client.models.generate_content.call_count == 3


def test_agent_retries_transient_503_and_succeeds() -> None:
    """Transient Gemini 503 errors are retried and succeed when a later attempt succeeds."""
    api_err = genai_errors.APIError(
        code=503,
        response_json={"error": {"message": "Temporarily unavailable"}},
    )
    valid_payload = json.dumps({"job_title": "Backend Engineer"})
    mock_client = MagicMock()
    mock_client.models.generate_content.side_effect = [
        api_err,
        SimpleNamespace(text=valid_payload),
    ]
    agent = JDAnalyzerAgent(api_key="test-key", client=mock_client, retry_delays=(0.0, 0.0))

    result = agent.analyze(SAMPLE_JD)

    assert result.job_title == "Backend Engineer"
    assert mock_client.models.generate_content.call_count == 2


# ---------------------------------------------------------------------------
# Integration tests for Flask API endpoints
# ---------------------------------------------------------------------------


def test_index_page_returns_html() -> None:
    """GET / returns 200 HTML page for testing the JD Analyzer in a browser."""
    app = create_app(analyzer=JDAnalyzerAgent(api_key="", client=_make_mock_client("{}")))
    client = app.test_client()

    response = client.get("/")

    assert response.status_code == 200
    assert "text/html" in response.content_type
    assert b"HireFlow AI" in response.data


def test_health_endpoint() -> None:
    """GET /api/health returns 200 and service health status."""
    app = create_app(analyzer=JDAnalyzerAgent(api_key="", client=_make_mock_client("{}")))
    client = app.test_client()

    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.get_json() == {
        "success": True,
        "status": "healthy",
        "service": "HireFlow AI",
    }


def test_api_analyze_job_success() -> None:
    """POST /api/analyze-job returns 200 and structured job analysis on valid input."""
    mock_payload = {
        "job_title": "Backend Engineer",
        "experience": "3+ years",
        "mandatory_skills": ["Python", "Flask"],
        "preferred_skills": ["Docker"],
        "responsibilities": ["Build REST APIs"],
        "education": "B.S. in Computer Science",
        "employment_type": "Full-time",
        "location": "Remote",
        "additional_requirements": [],
    }
    mock_client = _make_mock_client(json.dumps(mock_payload))
    app = create_app(analyzer=JDAnalyzerAgent(api_key="test-key", client=mock_client))
    test_client = app.test_client()

    response = test_client.post("/api/analyze-job", json={"job_description": SAMPLE_JD})

    assert response.status_code == 200
    body = response.get_json()
    assert body == {"success": True, "data": mock_payload}


def test_api_analyze_job_missing_field() -> None:
    """POST /api/analyze-job returns 400 when 'job_description' is missing."""
    app = create_app(analyzer=JDAnalyzerAgent(api_key="test-key", client=_make_mock_client("{}")))
    test_client = app.test_client()

    response = test_client.post("/api/analyze-job", json={"description": SAMPLE_JD})

    assert response.status_code == 400
    body = response.get_json()
    assert body["success"] is False
    assert "job_description" in body["error"]


@pytest.mark.parametrize("empty_value", ["", "   ", "\n"])
def test_api_analyze_job_empty_input(empty_value: str) -> None:
    """POST /api/analyze-job returns 400 when 'job_description' is empty."""
    app = create_app(analyzer=JDAnalyzerAgent(api_key="test-key", client=_make_mock_client("{}")))
    test_client = app.test_client()

    response = test_client.post("/api/analyze-job", json={"job_description": empty_value})

    assert response.status_code == 400
    body = response.get_json()
    assert body["success"] is False


@pytest.mark.parametrize(
    "invalid_payload",
    [
        {"job_description": 12345},
        {"job_description": ["Python", "Flask"]},
        {"job_description": None},
        {"job_description": {"text": "JD"}},
        ["not", "an", "object"],
    ],
)
def test_api_analyze_job_invalid_input_types(invalid_payload: object) -> None:
    """POST /api/analyze-job returns 400 for invalid payload or field types."""
    app = create_app(analyzer=JDAnalyzerAgent(api_key="test-key", client=_make_mock_client("{}")))
    test_client = app.test_client()

    response = test_client.post("/api/analyze-job", json=invalid_payload)

    assert response.status_code == 400
    body = response.get_json()
    assert body["success"] is False


def test_api_analyze_job_malformed_json_body() -> None:
    """POST /api/analyze-job returns 400 when request body is malformed JSON."""
    app = create_app(analyzer=JDAnalyzerAgent(api_key="test-key", client=_make_mock_client("{}")))
    test_client = app.test_client()

    response = test_client.post(
        "/api/analyze-job",
        data="{invalid-json",
        content_type="application/json",
    )

    assert response.status_code == 400
    body = response.get_json()
    assert body["success"] is False


def test_api_analyze_job_gemini_failure_does_not_leak_secrets() -> None:
    """Gemini API failure returns 502 without exposing API keys or stack traces."""
    secret_key = "AIzaSy-DO-NOT-EXPOSE-SECRET"
    mock_client = _make_mock_client(side_effect=RuntimeError(f"Connection failed for {secret_key}"))
    app = create_app(analyzer=JDAnalyzerAgent(api_key=secret_key, client=mock_client))
    test_client = app.test_client()

    response = test_client.post("/api/analyze-job", json={"job_description": SAMPLE_JD})

    assert response.status_code == 502
    raw_body = response.get_data(as_text=True)
    assert secret_key not in raw_body
    assert "RuntimeError" not in raw_body
    body = response.get_json()
    assert body["success"] is False


def test_api_analyze_job_unconfigured_api_key(monkeypatch: pytest.MonkeyPatch) -> None:
    """Unconfigured GEMINI_API_KEY returns 503 with a safe configuration message."""
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    app = create_app(analyzer=JDAnalyzerAgent(api_key=None))
    test_client = app.test_client()

    response = test_client.post("/api/analyze-job", json={"job_description": SAMPLE_JD})

    assert response.status_code == 503
    body = response.get_json()
    assert body["success"] is False
    assert "GEMINI_API_KEY" in body["error"]


def test_api_analyze_job_malformed_ai_response() -> None:
    """Malformed Gemini output returns 502 with a safe error message."""
    mock_client = _make_mock_client("not-json")
    app = create_app(analyzer=JDAnalyzerAgent(api_key="test-key", client=mock_client))
    test_client = app.test_client()

    response = test_client.post("/api/analyze-job", json={"job_description": SAMPLE_JD})

    assert response.status_code == 502
    body = response.get_json()
    assert body["success"] is False
    assert "invalid structured response" in body["error"].lower()


def test_api_analyze_job_rejects_non_json_content_type() -> None:
    """POST /api/analyze-job returns 415 JSON error when Content-Type is not application/json."""
    app = create_app(analyzer=JDAnalyzerAgent(api_key="test-key", client=_make_mock_client("{}")))
    test_client = app.test_client()

    response = test_client.post("/api/analyze-job", data="job_description=test", content_type="text/plain")

    assert response.status_code == 415
    body = response.get_json()
    assert body["success"] is False
    assert "application/json" in body["error"]

