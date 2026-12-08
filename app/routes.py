"""Flask API and web UI routes for HireFlow AI."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any, Callable, Tuple, Type, TypeVar

from flask import Blueprint, Response, current_app, g, jsonify, render_template, request
from pydantic import BaseModel
from werkzeug.exceptions import BadRequest, UnsupportedMediaType

from app.agents.base import (
    AIServiceError,
    ConfigurationError,
    InvalidInputError,
    MalformedResponseError,
)
from app.agents.candidate_ranker import CandidateInput, CandidateRankerAgent
from app.agents.candidate_screener import CandidateScreenerAgent
from app.agents.communication_agent import CommunicationAgent
from app.agents.interview_generator import DEFAULT_QUESTION_COUNT, InterviewGeneratorAgent
from app.agents.jd_analyzer import JDAnalyzerAgent
from app.agents.resume_parser import ResumeParserAgent
from app.auth.security import require_auth
from app.auth.supabase_client import (
    AuthConfigurationError,
    get_supabase_user_client,
    is_supabase_configured,
)
from app.services.document_parser import extract_text_from_upload
from app.services.pipeline import DEFAULT_PIPELINE_QUESTION_COUNT, HireFlowPipeline

logger = logging.getLogger(__name__)

ServiceT = TypeVar(
    "ServiceT",
    JDAnalyzerAgent,
    ResumeParserAgent,
    CandidateScreenerAgent,
    CandidateRankerAgent,
    InterviewGeneratorAgent,
    CommunicationAgent,
    HireFlowPipeline,
)

web_bp = Blueprint("web", __name__)
api_bp = Blueprint("api", __name__, url_prefix="/api")


@web_bp.get("/")
def index() -> str:
    """Serve the interactive browser UI for all HireFlow AI agents and LangGraph pipeline."""
    return render_template("index.html")


def _error_response(message: str, status_code: int) -> Tuple[Response, int]:
    """Build a standardized JSON error response."""
    return jsonify({"success": False, "error": message}), status_code


def _get_service(key: str, cls: Type[ServiceT]) -> ServiceT:
    """Retrieve a cached agent or pipeline instance from Flask extensions or create one."""
    instance = current_app.extensions.get(key)
    if isinstance(instance, cls):
        return instance
    instance = cls()
    current_app.extensions[key] = instance
    return instance


def _save_user_history(
    agent_type: str,
    title: str,
    input_summary: str,
    result_data: dict[str, Any],
    raw_jd: str | None = None,
) -> None:
    """Persist analysis output to Supabase scoped to the authenticated user."""
    if not is_supabase_configured():
        return
    user = getattr(g, "current_user", None)
    token = getattr(g, "access_token", None)
    if not user or not token:
        return

    try:
        db = get_supabase_user_client(token)
        db.table("analysis_history").insert(
            {
                "user_id": user["id"],
                "agent_type": agent_type,
                "title": title[:200],
                "input_summary": input_summary[:300],
                "result_json": result_data,
            }
        ).execute()
        if agent_type == "jd_analyzer" and raw_jd is not None:
            db.table("job_analyses").insert(
                {
                    "user_id": user["id"],
                    "job_title": str(result_data.get("job_title", ""))[:200],
                    "raw_jd": raw_jd,
                    "analysis_json": result_data,
                }
            ).execute()
    except Exception:
        logger.debug("Skipping history persistence (table may not be provisioned yet).")


def _execute_agent_action(
    action: Callable[[], BaseModel],
    route_name: str,
    *,
    history_meta: tuple[str, str, str] | None = None,
    raw_jd: str | None = None,
) -> Tuple[Response, int]:
    """Run an agent or pipeline action and map domain exceptions to safe HTTP JSON responses."""
    try:
        result = action()
    except InvalidInputError as exc:
        return _error_response(str(exc), 400)
    except ConfigurationError:
        return _error_response(
            "AI service is not configured. Please configure GEMINI_API_KEY.",
            503,
        )
    except MalformedResponseError:
        return _error_response(
            "Received an invalid structured response from the AI service.",
            502,
        )
    except AIServiceError as exc:
        return _error_response(str(exc), 502)
    except Exception:
        logger.exception("Unexpected error in %s.", route_name)
        return _error_response("An unexpected internal error occurred.", 500)

    result_dict = result.model_dump()
    if history_meta is not None:
        agent_type, title, summary = history_meta
        resolved_title = (
            str(result_dict.get("job_title") or result_dict.get("full_name") or title)
            if title == "auto"
            else title
        )
        _save_user_history(agent_type, resolved_title, summary, result_dict, raw_jd=raw_jd)

    return jsonify({"success": True, "data": result_dict}), 200


def _validate_text_or_object(value: Any, field_name: str) -> str | None:
    """Return an error message if value is neither a non-empty string nor a non-empty dict."""
    if isinstance(value, str):
        if not value.strip():
            return f"'{field_name}' must not be empty."
        return None
    if isinstance(value, dict):
        if not value:
            return f"'{field_name}' object must not be empty."
        return None
    return f"'{field_name}' must be a non-empty string or JSON object."


def _parse_json_object_body() -> tuple[dict[str, Any] | None, tuple[Response, int] | None]:
    """Parse and validate that the request body is a JSON object."""
    try:
        payload = request.get_json(force=False, silent=False)
    except UnsupportedMediaType:
        return None, _error_response("Content-Type must be application/json.", 415)
    except BadRequest:
        return None, _error_response("Request body must be valid JSON.", 400)

    if not isinstance(payload, dict):
        return None, _error_response("Request body must be a JSON object.", 400)

    return payload, None


def _parse_batch_candidates_request() -> tuple[Any, list[Any], dict[str, Any], tuple[Response, int] | None]:
    """Extract job_description, candidates list, and extra form/JSON params for batch routes."""
    if request.is_json:
        payload, err_resp = _parse_json_object_body()
        if err_resp is not None or payload is None:
            return None, [], {}, err_resp

        if "job_description" not in payload:
            return None, [], {}, _error_response("'job_description' field is required.", 400)
        if "candidates" not in payload:
            return None, [], {}, _error_response("'candidates' field is required.", 400)

        job_input = payload["job_description"]
        jd_err = _validate_text_or_object(job_input, "job_description")
        if jd_err:
            return None, [], {}, _error_response(jd_err, 400)

        raw_candidates = payload["candidates"]
        if not isinstance(raw_candidates, list) or not raw_candidates:
            return None, [], {}, _error_response("'candidates' must be a non-empty list.", 400)

        return job_input, raw_candidates, payload, None

    if request.mimetype == "multipart/form-data":
        job_raw = request.form.get("job_description", "")
        if not isinstance(job_raw, str) or not job_raw.strip():
            return (
                None,
                [],
                {},
                _error_response("'job_description' form field is required and must not be empty.", 400),
            )

        candidates_input: list[Any] = []
        uploaded_files = [
            f for f in [*request.files.getlist("files"), *request.files.getlist("file")] if f.filename
        ]
        for uploaded in uploaded_files:
            try:
                text = extract_text_from_upload(uploaded)
            except InvalidInputError as exc:
                return None, [], {}, _error_response(str(exc), 400)
            cid = Path(uploaded.filename or "").stem or "Candidate"
            candidates_input.append(CandidateInput(candidate_id=cid, resume=text))

        if "candidates" in request.form and request.form["candidates"].strip():
            try:
                extra = json.loads(request.form["candidates"])
            except json.JSONDecodeError:
                return None, [], {}, _error_response("'candidates' form field must be valid JSON.", 400)
            if not isinstance(extra, list):
                return None, [], {}, _error_response("'candidates' form field must be a JSON list.", 400)
            candidates_input.extend(extra)

        if not candidates_input:
            return (
                None,
                [],
                {},
                _error_response("Provide one or more resume files ('files') or 'candidates' JSON.", 400),
            )

        return job_raw, candidates_input, request.form.to_dict(), None

    return (
        None,
        [],
        {},
        _error_response("Content-Type must be application/json or multipart/form-data.", 415),
    )


@api_bp.get("/health")
def health_check() -> Tuple[Response, int]:
    """Return service health status."""
    return (
        jsonify(
            {
                "success": True,
                "status": "healthy",
                "service": "HireFlow AI",
            }
        ),
        200,
    )


@api_bp.post("/analyze-job")
@require_auth
def analyze_job() -> Tuple[Response, int]:
    """Analyze a job description and return structured JSON extraction."""
    payload, err_resp = _parse_json_object_body()
    if err_resp is not None or payload is None:
        return err_resp  # type: ignore[return-value]

    if "job_description" not in payload:
        return _error_response("'job_description' field is required.", 400)

    job_description = payload["job_description"]
    if not isinstance(job_description, str):
        return _error_response("'job_description' must be a string.", 400)

    if not job_description.strip():
        return _error_response("'job_description' must not be empty.", 400)

    analyzer = _get_service("jd_analyzer", JDAnalyzerAgent)
    return _execute_agent_action(
        lambda: analyzer.analyze(job_description),
        "/api/analyze-job",
        history_meta=("jd_analyzer", "auto", job_description[:200]),
        raw_jd=job_description,
    )


@api_bp.post("/parse-resume")
@require_auth
def parse_resume() -> Tuple[Response, int]:
    """Parse a resume from JSON text or a multipart file upload (.pdf, .docx, .txt)."""
    if request.is_json:
        payload, err_resp = _parse_json_object_body()
        if err_resp is not None or payload is None:
            return err_resp  # type: ignore[return-value]

        if "resume_text" not in payload:
            return _error_response("'resume_text' field is required.", 400)

        resume_text = payload["resume_text"]
        if not isinstance(resume_text, str):
            return _error_response("'resume_text' must be a string.", 400)

        if not resume_text.strip():
            return _error_response("'resume_text' must not be empty.", 400)

        extracted_text = resume_text
    elif request.mimetype == "multipart/form-data":
        if "file" in request.files and request.files["file"].filename:
            try:
                extracted_text = extract_text_from_upload(request.files["file"])
            except InvalidInputError as exc:
                return _error_response(str(exc), 400)
        elif "resume_text" in request.form:
            form_text = request.form["resume_text"]
            if not form_text.strip():
                return _error_response("'resume_text' must not be empty.", 400)
            extracted_text = form_text
        else:
            return _error_response(
                "Provide a 'file' upload (.pdf, .docx, .txt) or 'resume_text'.",
                400,
            )
    else:
        return _error_response(
            "Content-Type must be application/json or multipart/form-data.",
            415,
        )

    parser = _get_service("resume_parser", ResumeParserAgent)
    return _execute_agent_action(
        lambda: parser.parse(extracted_text),
        "/api/parse-resume",
        history_meta=("resume_parser", "auto", extracted_text[:200]),
    )


@api_bp.post("/screen-candidate")
@require_auth
def screen_candidate() -> Tuple[Response, int]:
    """Screen a candidate resume against a job description (JSON or multipart upload)."""
    job_input: Any
    resume_input: Any

    if request.is_json:
        payload, err_resp = _parse_json_object_body()
        if err_resp is not None or payload is None:
            return err_resp  # type: ignore[return-value]

        if "job_description" not in payload:
            return _error_response("'job_description' field is required.", 400)
        if "resume" not in payload:
            return _error_response("'resume' field is required.", 400)

        job_input = payload["job_description"]
        resume_input = payload["resume"]

        jd_err = _validate_text_or_object(job_input, "job_description")
        if jd_err:
            return _error_response(jd_err, 400)

        resume_err = _validate_text_or_object(resume_input, "resume")
        if resume_err:
            return _error_response(resume_err, 400)
    elif request.mimetype == "multipart/form-data":
        job_input = request.form.get("job_description", "")
        if not isinstance(job_input, str) or not job_input.strip():
            return _error_response("'job_description' form field is required and must not be empty.", 400)

        if "file" in request.files and request.files["file"].filename:
            try:
                resume_input = extract_text_from_upload(request.files["file"])
            except InvalidInputError as exc:
                return _error_response(str(exc), 400)
        elif "resume" in request.form and request.form["resume"].strip():
            resume_input = request.form["resume"]
        else:
            return _error_response(
                "Provide a 'file' upload (.pdf, .docx, .txt) or 'resume' form field.",
                400,
            )
    else:
        return _error_response(
            "Content-Type must be application/json or multipart/form-data.",
            415,
        )

    screener = _get_service("candidate_screener", CandidateScreenerAgent)
    return _execute_agent_action(
        lambda: screener.screen(job_input, resume_input),
        "/api/screen-candidate",
        history_meta=("candidate_screener", "Candidate Screening", str(job_input)[:200]),
    )


@api_bp.post("/rank-candidates")
@require_auth
def rank_candidates() -> Tuple[Response, int]:
    """Score and rank one or more candidates against a job description."""
    job_input, candidates_input, _meta, err_resp = _parse_batch_candidates_request()
    if err_resp is not None:
        return err_resp

    ranker = _get_service("candidate_ranker", CandidateRankerAgent)
    return _execute_agent_action(
        lambda: ranker.rank(job_input, candidates_input),
        "/api/rank-candidates",
        history_meta=("candidate_ranker", f"Ranked {len(candidates_input)} Candidate(s)", str(job_input)[:200]),
    )


@api_bp.post("/generate-questions")
@require_auth
def generate_questions() -> Tuple[Response, int]:
    """Generate tailored interview questions from a JD and optional candidate resume/screening."""
    job_input: Any
    resume_input: Any = None
    screening_input: Any = None
    focus_areas: Any = None
    question_count: Any = DEFAULT_QUESTION_COUNT

    if request.is_json:
        payload, err_resp = _parse_json_object_body()
        if err_resp is not None or payload is None:
            return err_resp  # type: ignore[return-value]

        if "job_description" not in payload:
            return _error_response("'job_description' field is required.", 400)

        job_input = payload["job_description"]
        jd_err = _validate_text_or_object(job_input, "job_description")
        if jd_err:
            return _error_response(jd_err, 400)

        resume_input = payload.get("resume")
        screening_input = payload.get("screening")
        focus_areas = payload.get("focus_areas")
        question_count = payload.get("question_count", DEFAULT_QUESTION_COUNT)
    elif request.mimetype == "multipart/form-data":
        job_input = request.form.get("job_description", "")
        if not isinstance(job_input, str) or not job_input.strip():
            return _error_response("'job_description' form field is required and must not be empty.", 400)

        if "file" in request.files and request.files["file"].filename:
            try:
                resume_input = extract_text_from_upload(request.files["file"])
            except InvalidInputError as exc:
                return _error_response(str(exc), 400)
        elif "resume" in request.form and request.form["resume"].strip():
            resume_input = request.form["resume"]

        focus_areas = request.form.get("focus_areas")
        if "question_count" in request.form and request.form["question_count"].strip():
            try:
                question_count = int(request.form["question_count"])
            except ValueError:
                return _error_response("'question_count' must be an integer.", 400)
    else:
        return _error_response(
            "Content-Type must be application/json or multipart/form-data.",
            415,
        )

    generator = _get_service("interview_generator", InterviewGeneratorAgent)
    return _execute_agent_action(
        lambda: generator.generate(
            job_description=job_input,
            resume=resume_input,
            screening=screening_input,
            focus_areas=focus_areas,
            question_count=question_count,
        ),
        "/api/generate-questions",
        history_meta=("interview_generator", "Interview Plan", str(job_input)[:200]),
    )


@api_bp.post("/draft-communication")
@require_auth
def draft_communication() -> Tuple[Response, int]:
    """Draft a tailored recruitment email for a candidate."""
    payload, err_resp = _parse_json_object_body()
    if err_resp is not None or payload is None:
        return err_resp  # type: ignore[return-value]

    for required_field in ("message_type", "job_description", "candidate"):
        if required_field not in payload:
            return _error_response(f"'{required_field}' field is required.", 400)

    comm_agent = _get_service("communication_agent", CommunicationAgent)
    return _execute_agent_action(
        lambda: comm_agent.draft(
            message_type=payload["message_type"],
            job_description=payload["job_description"],
            candidate=payload["candidate"],
            assessment=payload.get("assessment"),
            tone=payload.get("tone", "professional"),
            custom_notes=payload.get("custom_notes"),
        ),
        "/api/draft-communication",
        history_meta=("communication_agent", f"Email ({payload.get('message_type', '')})", str(payload.get("job_description", ""))[:200]),
    )


@api_bp.post("/run-pipeline")
@require_auth
def run_pipeline() -> Tuple[Response, int]:
    """Execute the end-to-end LangGraph recruitment pipeline across Agents 01–06."""
    job_input, candidates_input, meta, err_resp = _parse_batch_candidates_request()
    if err_resp is not None:
        return err_resp

    raw_count = meta.get("question_count", DEFAULT_PIPELINE_QUESTION_COUNT)
    if isinstance(raw_count, str):
        if raw_count.strip():
            try:
                question_count: Any = int(raw_count)
            except ValueError:
                return _error_response("'question_count' must be an integer.", 400)
        else:
            question_count = DEFAULT_PIPELINE_QUESTION_COUNT
    else:
        question_count = raw_count

    tone = meta.get("tone", "professional")
    pipeline = _get_service("hireflow_pipeline", HireFlowPipeline)
    return _execute_agent_action(
        lambda: pipeline.run(
            job_description=job_input,
            candidates=candidates_input,
            question_count=question_count,
            tone=tone,
        ),
        "/api/run-pipeline",
        history_meta=("hireflow_pipeline", f"Pipeline ({len(candidates_input)} Candidate(s))", str(job_input)[:200]),
    )


@api_bp.get("/history")
@require_auth
def list_history() -> Tuple[Response, int]:
    """List the authenticated user's own analysis history (enforced by RLS)."""
    try:
        db = get_supabase_user_client(g.access_token)
        res = (
            db.table("analysis_history")
            .select("id, agent_type, title, input_summary, result_json, created_at")
            .eq("user_id", g.current_user["id"])
            .order("created_at", desc=True)
            .limit(50)
            .execute()
        )
        rows = getattr(res, "data", None) or []
    except AuthConfigurationError as exc:
        return _error_response(str(exc), 503)
    except Exception as exc:
        msg = str(exc).lower()
        if "does not exist" in msg or "pgrst205" in msg or "could not find the table" in msg:
            return _error_response(
                "Analysis history table is not provisioned yet. Run supabase/schema.sql in your Supabase SQL Editor.",
                503,
            )
        logger.warning("Failed to fetch user analysis history: %s", type(exc).__name__)
        return _error_response("Unable to load analysis history.", 500)

    return jsonify({"success": True, "data": rows}), 200


@api_bp.delete("/history/<record_id>")
@require_auth
def delete_history_item(record_id: str) -> Tuple[Response, int]:
    """Delete a single analysis history record owned by the authenticated user."""
    try:
        db = get_supabase_user_client(g.access_token)
        res = (
            db.table("analysis_history")
            .delete()
            .eq("id", record_id)
            .eq("user_id", g.current_user["id"])
            .execute()
        )
        deleted = getattr(res, "data", None) or []
        if not deleted:
            return _error_response("Record not found or access denied.", 404)
    except AuthConfigurationError as exc:
        return _error_response(str(exc), 503)
    except Exception:
        return _error_response("Unable to delete history record.", 500)

    return jsonify({"success": True, "data": {"deleted": record_id}}), 200
