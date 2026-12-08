"""Automated tests for the LangGraph end-to-end HireFlow pipeline and /api/run-pipeline."""

from __future__ import annotations

import io
import json
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from docx import Document

from app import create_app
from app.agents.base import InvalidInputError
from app.agents.candidate_ranker import CandidateInput, CandidateRankerAgent
from app.agents.candidate_screener import CandidateScreenerAgent
from app.agents.communication_agent import CommunicationAgent
from app.agents.interview_generator import InterviewGeneratorAgent
from app.agents.jd_analyzer import JDAnalyzerAgent
from app.agents.resume_parser import ResumeParserAgent
from app.services.pipeline import HireFlowPipeline, PipelineResult

SAMPLE_JD = "Backend Engineer: Python, Flask, MongoDB."


def _mock_agent_client(*responses: dict[str, object]) -> MagicMock:
    """Create a mock Gemini client yielding sequential JSON responses."""
    client = MagicMock()
    client.models.generate_content.side_effect = [
        SimpleNamespace(text=json.dumps(item)) for item in responses
    ]
    return client


def _build_docx_bytes(text: str) -> bytes:
    doc = Document()
    doc.add_paragraph(text)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def _build_pipeline(decisions: tuple[str, str] = ("shortlisted", "rejected")) -> HireFlowPipeline:
    """Build a HireFlowPipeline backed by mocked Gemini responses for 2 candidates."""
    jd_client = _mock_agent_client(
        {
            "job_title": "Backend Engineer",
            "experience": "3+ years",
            "mandatory_skills": ["Python", "Flask", "MongoDB"],
            "preferred_skills": [],
            "responsibilities": ["Build APIs"],
            "education": "",
            "employment_type": "Full-time",
            "location": "Remote",
            "additional_requirements": [],
        }
    )
    resume_client = _mock_agent_client(
        {"full_name": "Alice", "email": "alice@example.com", "skills": ["Python", "Flask", "MongoDB"]},
        {"full_name": "Bob", "email": "bob@example.com", "skills": ["Excel"]},
    )
    screener_client = _mock_agent_client(
        {"decision": decisions[0], "eligible": decisions[0] != "rejected", "summary": "Alice fit."},
        {"decision": decisions[1], "eligible": decisions[1] != "rejected", "summary": "Bob fit."},
    )
    ranker_client = _mock_agent_client(
        {
            "ranked_candidates": [
                {
                    "rank": 1,
                    "candidate_id": "Alice",
                    "overall_score": 92 if decisions[0] != "rejected" else 30,
                    "skills_score": 95,
                    "experience_score": 90,
                    "education_score": 85,
                    "recommendation": "strong_hire" if decisions[0] != "rejected" else "weak_fit",
                    "key_highlights": ["Full stack match"],
                    "deductions": [],
                    "rationale": "Strong fit.",
                },
                {
                    "rank": 2,
                    "candidate_id": "Bob",
                    "overall_score": 25,
                    "skills_score": 20,
                    "experience_score": 30,
                    "education_score": 50,
                    "recommendation": "weak_fit",
                    "key_highlights": [],
                    "deductions": ["Missing Python/Flask/MongoDB"],
                    "rationale": "Weak fit.",
                },
            ],
            "top_candidate": "Alice",
            "comparison_summary": "Alice leads.",
        }
    )
    iq_client = _mock_agent_client(
        {
            "role_title": "Backend Engineer",
            "candidate_name": "Alice",
            "interview_focus": ["Flask"],
            "questions": [
                {
                    "category": "technical",
                    "difficulty": "medium",
                    "question": "How do you design Flask REST APIs?",
                    "skill_targeted": "Flask",
                    "expected_good_answer": "Blueprints, validation, error handling.",
                    "follow_up_question": "How do you structure tests?",
                }
            ],
            "evaluation_rubric": ["API clarity"],
        }
    )
    comm_client = _mock_agent_client(
        {
            "message_type": "interview_invitation" if decisions[0] == "shortlisted" else "rejection",
            "recipient_name": "Alice",
            "recipient_email": "alice@example.com",
            "subject": "Next Steps — Backend Engineer",
            "body": "Hi Alice, update on your application.",
            "call_to_action": "",
            "key_points_included": [],
        },
        {
            "message_type": "rejection",
            "recipient_name": "Bob",
            "recipient_email": "bob@example.com",
            "subject": "Application Update — Backend Engineer",
            "body": "Hi Bob, thank you for applying.",
            "call_to_action": "",
            "key_points_included": [],
        },
    )

    return HireFlowPipeline(
        jd_analyzer=JDAnalyzerAgent(api_key="k", client=jd_client),
        resume_parser=ResumeParserAgent(api_key="k", client=resume_client),
        screener=CandidateScreenerAgent(api_key="k", client=screener_client),
        ranker=CandidateRankerAgent(api_key="k", client=ranker_client),
        interview_generator=InterviewGeneratorAgent(api_key="k", client=iq_client),
        communication_agent=CommunicationAgent(api_key="k", client=comm_client),
    )


def test_langgraph_pipeline_executes_all_six_agents() -> None:
    """Pipeline runs Agents 01–06 via LangGraph when a candidate advances."""
    pipeline = _build_pipeline(decisions=("shortlisted", "rejected"))

    result = pipeline.run(
        job_description=SAMPLE_JD,
        candidates=[
            CandidateInput(candidate_id="Alice", resume="Alice resume"),
            CandidateInput(candidate_id="Bob", resume="Bob resume"),
        ],
        question_count=1,
    )

    assert isinstance(result, PipelineResult)
    assert result.executed_steps == [
        "analyze_jd",
        "parse_resumes",
        "screen_candidates",
        "rank_candidates",
        "generate_interviews",
        "draft_communications",
    ]
    assert result.job_analysis.job_title == "Backend Engineer"
    assert result.ranking_result.top_candidate == "Alice"
    assert list(result.interview_plans.keys()) == ["Alice"]
    assert result.communications["Alice"].message_type == "interview_invitation"
    assert result.communications["Bob"].message_type == "rejection"


def test_langgraph_pipeline_skips_interviews_when_all_rejected() -> None:
    """LangGraph conditional edge skips generate_interviews when all candidates are rejected."""
    pipeline = _build_pipeline(decisions=("rejected", "rejected"))

    result = pipeline.run(
        job_description=SAMPLE_JD,
        candidates=[
            CandidateInput(candidate_id="Alice", resume="Alice resume"),
            CandidateInput(candidate_id="Bob", resume="Bob resume"),
        ],
    )

    assert result.executed_steps == [
        "analyze_jd",
        "parse_resumes",
        "screen_candidates",
        "rank_candidates",
        "draft_communications",
    ]
    assert result.interview_plans == {}
    assert result.communications["Alice"].message_type == "rejection"
    assert result.communications["Bob"].message_type == "rejection"


@pytest.mark.parametrize(
    ("jd", "cands", "q_count", "tone"),
    [
        ("", ["Resume"], 5, "professional"),
        (SAMPLE_JD, [], 5, "professional"),
        (SAMPLE_JD, ["Resume"], 0, "professional"),
        (SAMPLE_JD, ["Resume"], 5, "invalid_tone"),
    ],
)
def test_pipeline_rejects_invalid_inputs(
    jd: object,
    cands: object,
    q_count: int,
    tone: str,
) -> None:
    """Pipeline validates inputs upfront and raises InvalidInputError."""
    pipeline = _build_pipeline()
    with pytest.raises(InvalidInputError):
        pipeline.run(jd, cands, question_count=q_count, tone=tone)  # type: ignore[arg-type]


def test_ui_has_all_tabs_and_pipeline_endpoint_works() -> None:
    """GET / serves all 7 tabs and POST /api/run-pipeline supports JSON & multipart files."""
    pipeline = _build_pipeline()
    app = create_app(pipeline=pipeline)
    client = app.test_client()

    ui_resp = client.get("/")
    assert ui_resp.status_code == 200
    for marker in (
        b"01: JD Analyzer",
        b"02: Resume Parser",
        b"03: Screener",
        b"04: Ranker",
        b"05: Interview Qs",
        b"06: Communication",
        b"LangGraph Pipeline",
        b"/api/generate-questions",
        b"/api/draft-communication",
        b"/api/run-pipeline",
    ):
        assert marker in ui_resp.data

    # Run via JSON
    resp_json = client.post(
        "/api/run-pipeline",
        json={
            "job_description": SAMPLE_JD,
            "candidates": [
                {"candidate_id": "Alice", "resume": "Alice Python Flask MongoDB"},
                {"candidate_id": "Bob", "resume": "Bob Excel"},
            ],
            "question_count": 1,
        },
    )
    assert resp_json.status_code == 200
    data = resp_json.get_json()["data"]
    assert data["ranking_result"]["top_candidate"] == "Alice"
    assert "generate_interviews" in data["executed_steps"]

    # Run via multipart file uploads using a fresh pipeline mock sequence
    app2 = create_app(pipeline=_build_pipeline())
    resp_mp = app2.test_client().post(
        "/api/run-pipeline",
        data={
            "job_description": SAMPLE_JD,
            "files": [
                (io.BytesIO(_build_docx_bytes("Alice Python")), "Alice.docx"),
                (io.BytesIO(_build_docx_bytes("Bob Excel")), "Bob.docx"),
            ],
        },
        content_type="multipart/form-data",
    )
    assert resp_mp.status_code == 200

    assert client.post("/api/run-pipeline", json={}).status_code == 400
    assert client.post("/api/run-pipeline", data="x", content_type="text/plain").status_code == 415
