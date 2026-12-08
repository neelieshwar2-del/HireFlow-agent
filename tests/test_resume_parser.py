"""Automated tests for HireFlow AI Resume Parser agent, document parser, and API."""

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
from app.agents.jd_analyzer import JDAnalyzerAgent
from app.agents.resume_parser import ParsedResume, ResumeParserAgent
from app.services.document_parser import extract_text_from_bytes

SAMPLE_RESUME_TEXT = """
Jane Doe
jane.doe@example.com | +91-9876543210 | Hyderabad, India

Summary:
Backend Python Developer with 3 years of experience building Flask APIs.

Skills:
Python, Flask, MongoDB, Docker, Git

Experience:
Software Engineer at Acme Tech (2023 - Present)
- Built RESTful APIs using Flask and Pydantic.
- Maintained MongoDB collections and queries.

Education:
B.Tech in Computer Science, JNTU Hyderabad (2022)

Certifications:
AWS Certified Developer - Associate

Projects:
HireFlow Recruitment Automation

Languages:
English, Hindi
""".strip()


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


def _build_sample_docx_bytes(text: str) -> bytes:
    """Create a valid in-memory DOCX document containing the given text."""
    doc = Document()
    for line in text.splitlines():
        doc.add_paragraph(line)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def _build_sample_pdf_bytes(text: str) -> bytes:
    """Create a minimal valid single-page PDF containing extractable ASCII text."""
    escaped = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    stream = f"BT /F1 12 Tf 72 720 Td ({escaped}) Tj ET".encode("latin-1")

    objects = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
        (
            b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            b"/Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>\nendobj\n"
        ),
        (
            f"4 0 obj\n<< /Length {len(stream)} >>\nstream\n".encode("latin-1")
            + stream
            + b"\nendstream\nendobj\n"
        ),
        b"5 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n",
    ]

    output = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objects:
        offsets.append(len(output))
        output.extend(obj)

    xref_offset = len(output)
    output.extend(f"xref\n0 {len(objects) + 1}\n".encode("latin-1"))
    output.extend(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        output.extend(f"{off:010d} 00000 n \n".encode("latin-1"))
    output.extend(
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_offset}\n%%EOF\n".encode(
            "latin-1"
        )
    )
    return bytes(output)


# ---------------------------------------------------------------------------
# Unit tests for ResumeParserAgent
# ---------------------------------------------------------------------------


def test_resume_parser_valid_resume_text() -> None:
    """Valid resume text returns a validated ParsedResume object."""
    expected_payload = {
        "full_name": "Jane Doe",
        "email": "jane.doe@example.com",
        "phone": "+91-9876543210",
        "location": "Hyderabad, India",
        "summary": "Backend Python Developer with 3 years of experience building Flask APIs.",
        "total_experience": "3 years",
        "skills": ["Python", "Flask", "MongoDB", "Docker", "Git"],
        "experience": [
            {
                "job_title": "Software Engineer",
                "company": "Acme Tech",
                "duration": "2023 - Present",
                "responsibilities": [
                    "Built RESTful APIs using Flask and Pydantic.",
                    "Maintained MongoDB collections and queries.",
                ],
            }
        ],
        "education": [
            {
                "degree": "B.Tech in Computer Science",
                "institution": "JNTU Hyderabad",
                "year": "2022",
            }
        ],
        "certifications": ["AWS Certified Developer - Associate"],
        "projects": ["HireFlow Recruitment Automation"],
        "languages": ["English", "Hindi"],
    }
    mock_client = _make_mock_client(json.dumps(expected_payload))
    agent = ResumeParserAgent(api_key="test-key", client=mock_client)

    result = agent.parse(SAMPLE_RESUME_TEXT)

    assert isinstance(result, ParsedResume)
    assert result.full_name == "Jane Doe"
    assert result.email == "jane.doe@example.com"
    assert result.skills == ["Python", "Flask", "MongoDB", "Docker", "Git"]
    assert len(result.experience) == 1
    assert result.experience[0].company == "Acme Tech"
    assert len(result.education) == 1
    assert result.education[0].institution == "JNTU Hyderabad"
    assert result.certifications == ["AWS Certified Developer - Associate"]


def test_resume_parser_handles_missing_and_null_fields() -> None:
    """Omitted or null resume fields normalize to empty strings and lists."""
    partial_payload = {
        "full_name": "Alex Smith",
        "email": None,
        "skills": ["Python", " ", "SQL"],
        "experience": None,
        "education": None,
    }
    mock_client = _make_mock_client(json.dumps(partial_payload))
    agent = ResumeParserAgent(api_key="test-key", client=mock_client)

    result = agent.parse("Alex Smith - Python, SQL")

    assert result.full_name == "Alex Smith"
    assert result.email == ""
    assert result.phone == ""
    assert result.skills == ["Python", "SQL"]
    assert result.experience == []
    assert result.education == []
    assert result.projects == []


@pytest.mark.parametrize("bad_input", ["", "   ", "\n\t", None, 123, ["resume"]])
def test_resume_parser_rejects_empty_or_invalid_input(bad_input: object) -> None:
    """Empty or non-string resume input raises InvalidInputError without calling Gemini."""
    mock_client = _make_mock_client("{}")
    agent = ResumeParserAgent(api_key="test-key", client=mock_client)

    with pytest.raises(InvalidInputError):
        agent.parse(bad_input)  # type: ignore[arg-type]

    mock_client.models.generate_content.assert_not_called()


@pytest.mark.parametrize(
    "malformed_text",
    [
        "",
        None,
        "not json",
        '["array"]',
        json.dumps({"skills": "Python"}),
    ],
)
def test_resume_parser_raises_on_malformed_response(malformed_text: str | None) -> None:
    """Malformed AI responses raise MalformedResponseError."""
    mock_client = _make_mock_client(malformed_text)
    agent = ResumeParserAgent(api_key="test-key", client=mock_client)

    with pytest.raises(MalformedResponseError):
        agent.parse(SAMPLE_RESUME_TEXT)


def test_resume_parser_raises_on_missing_key_and_api_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Missing API key raises ConfigurationError and Gemini APIError raises AIServiceError."""
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    unconfigured = ResumeParserAgent(api_key=None)
    with pytest.raises(ConfigurationError):
        unconfigured.parse(SAMPLE_RESUME_TEXT)

    api_err = genai_errors.APIError(code=500, response_json={"error": {"message": "Server error"}})
    failing = ResumeParserAgent(api_key="secret-key", client=_make_mock_client(side_effect=api_err))
    with pytest.raises(AIServiceError) as exc_info:
        failing.parse(SAMPLE_RESUME_TEXT)
    assert "secret-key" not in str(exc_info.value)


# ---------------------------------------------------------------------------
# Unit tests for document_parser service (PDF / DOCX / TXT)
# ---------------------------------------------------------------------------


def test_document_parser_extracts_txt_docx_and_pdf() -> None:
    """Document parser extracts text from TXT, DOCX, and PDF bytes."""
    txt = extract_text_from_bytes("resume.txt", b"Jane Doe - Python Developer")
    assert "Jane Doe" in txt

    docx_bytes = _build_sample_docx_bytes("Jane Doe\nPython and Flask Developer")
    docx_text = extract_text_from_bytes("resume.docx", docx_bytes)
    assert "Python and Flask Developer" in docx_text

    pdf_bytes = _build_sample_pdf_bytes("Jane Doe Python Developer")
    pdf_text = extract_text_from_bytes("resume.pdf", pdf_bytes)
    assert "Jane Doe Python Developer" in pdf_text


@pytest.mark.parametrize(
    ("filename", "data"),
    [
        ("malware.exe", b"MZ"),
        ("photo.png", b"PNG"),
        ("empty.txt", b""),
        ("whitespace.txt", b"   \n\t  "),
        ("corrupt.pdf", b"not-a-real-pdf"),
        ("corrupt.docx", b"not-a-real-docx"),
    ],
)
def test_document_parser_rejects_invalid_files(filename: str, data: bytes) -> None:
    """Unsupported, empty, or corrupted files raise InvalidInputError."""
    with pytest.raises(InvalidInputError):
        extract_text_from_bytes(filename, data)


# ---------------------------------------------------------------------------
# Integration tests for Flask /api/parse-resume and UI
# ---------------------------------------------------------------------------


def test_ui_includes_resume_parser_tab() -> None:
    """GET / serves the tabbed UI including both JD Analyzer and Resume Parser."""
    app = create_app(
        analyzer=JDAnalyzerAgent(api_key="", client=_make_mock_client("{}")),
        resume_parser=ResumeParserAgent(api_key="", client=_make_mock_client("{}")),
    )
    client = app.test_client()

    response = client.get("/")

    assert response.status_code == 200
    assert b"01: JD Analyzer" in response.data
    assert b"02: Resume Parser" in response.data
    assert b"/api/parse-resume" in response.data


def test_api_parse_resume_json_success() -> None:
    """POST /api/parse-resume accepts JSON resume_text and returns structured data."""
    mock_payload = {
        "full_name": "Jane Doe",
        "email": "jane@example.com",
        "phone": "",
        "location": "Hyderabad",
        "summary": "",
        "total_experience": "3 years",
        "skills": ["Python", "Flask"],
        "experience": [],
        "education": [],
        "certifications": [],
        "projects": [],
        "languages": [],
    }
    mock_client = _make_mock_client(json.dumps(mock_payload))
    app = create_app(resume_parser=ResumeParserAgent(api_key="test-key", client=mock_client))
    test_client = app.test_client()

    response = test_client.post("/api/parse-resume", json={"resume_text": SAMPLE_RESUME_TEXT})

    assert response.status_code == 200
    assert response.get_json() == {"success": True, "data": mock_payload}


def test_api_parse_resume_multipart_docx_and_pdf_success() -> None:
    """POST /api/parse-resume accepts uploaded DOCX and PDF files."""
    mock_payload = {"full_name": "Jane Doe", "skills": ["Python"]}
    mock_client = _make_mock_client(json.dumps(mock_payload))
    app = create_app(resume_parser=ResumeParserAgent(api_key="test-key", client=mock_client))
    test_client = app.test_client()

    docx_bytes = _build_sample_docx_bytes("Jane Doe\nSkills: Python")
    resp_docx = test_client.post(
        "/api/parse-resume",
        data={"file": (io.BytesIO(docx_bytes), "candidate.docx")},
        content_type="multipart/form-data",
    )
    assert resp_docx.status_code == 200
    assert resp_docx.get_json()["data"]["full_name"] == "Jane Doe"

    pdf_bytes = _build_sample_pdf_bytes("Jane Doe Python")
    resp_pdf = test_client.post(
        "/api/parse-resume",
        data={"file": (io.BytesIO(pdf_bytes), "candidate.pdf")},
        content_type="multipart/form-data",
    )
    assert resp_pdf.status_code == 200
    assert resp_pdf.get_json()["data"]["skills"] == ["Python"]


def test_api_parse_resume_validation_and_error_cases(monkeypatch: pytest.MonkeyPatch) -> None:
    """POST /api/parse-resume handles missing fields, bad files, 415, 502, and 503."""
    app = create_app(
        resume_parser=ResumeParserAgent(api_key="test-key", client=_make_mock_client("{}")),
    )
    test_client = app.test_client()

    # Missing JSON field
    assert test_client.post("/api/parse-resume", json={}).status_code == 400
    # Empty JSON text
    assert test_client.post("/api/parse-resume", json={"resume_text": "   "}).status_code == 400
    # Unsupported file upload
    bad_file_resp = test_client.post(
        "/api/parse-resume",
        data={"file": (io.BytesIO(b"abc"), "resume.exe")},
        content_type="multipart/form-data",
    )
    assert bad_file_resp.status_code == 400
    # Unsupported Content-Type
    assert (
        test_client.post("/api/parse-resume", data="plain", content_type="text/plain").status_code
        == 415
    )

    # Unconfigured API key -> 503
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    app_no_key = create_app(resume_parser=ResumeParserAgent(api_key=None))
    assert (
        app_no_key.test_client()
        .post("/api/parse-resume", json={"resume_text": SAMPLE_RESUME_TEXT})
        .status_code
        == 503
    )

    # Upstream failure -> 502 without leaking secret
    secret = "AIzaSy-SECRET-KEY-TEST"
    app_fail = create_app(
        resume_parser=ResumeParserAgent(
            api_key=secret,
            client=_make_mock_client(side_effect=RuntimeError(f"Error with {secret}")),
        )
    )
    fail_resp = app_fail.test_client().post(
        "/api/parse-resume", json={"resume_text": SAMPLE_RESUME_TEXT}
    )
    assert fail_resp.status_code == 502
    assert secret not in fail_resp.get_data(as_text=True)
