"""HireFlow AI Flask application factory."""

from __future__ import annotations

import os
from typing import Optional

from dotenv import load_dotenv
from flask import Flask, Response, jsonify, request

from app.agents.candidate_ranker import CandidateRankerAgent
from app.agents.candidate_screener import CandidateScreenerAgent
from app.agents.communication_agent import CommunicationAgent
from app.agents.interview_generator import InterviewGeneratorAgent
from app.agents.jd_analyzer import JDAnalyzerAgent
from app.agents.resume_parser import ResumeParserAgent
from app.auth import auth_bp, limiter
from app.routes import api_bp, web_bp
from app.services.pipeline import HireFlowPipeline

load_dotenv()


def create_app(
    analyzer: Optional[JDAnalyzerAgent] = None,
    resume_parser: Optional[ResumeParserAgent] = None,
    screener: Optional[CandidateScreenerAgent] = None,
    ranker: Optional[CandidateRankerAgent] = None,
    interview_generator: Optional[InterviewGeneratorAgent] = None,
    communication_agent: Optional[CommunicationAgent] = None,
    pipeline: Optional[HireFlowPipeline] = None,
) -> Flask:
    """Create and configure the HireFlow AI Flask application.

    Args:
        analyzer: Optional JDAnalyzerAgent instance (primarily for testing).
        resume_parser: Optional ResumeParserAgent instance (primarily for testing).
        screener: Optional CandidateScreenerAgent instance (primarily for testing).
        ranker: Optional CandidateRankerAgent instance (primarily for testing).
        interview_generator: Optional InterviewGeneratorAgent instance (primarily for testing).
        communication_agent: Optional CommunicationAgent instance (primarily for testing).
        pipeline: Optional HireFlowPipeline instance (primarily for testing).

    Returns:
        Configured Flask application instance.
    """
    app = Flask(__name__)

    jd_agent = analyzer if analyzer is not None else JDAnalyzerAgent()
    resume_agent = resume_parser if resume_parser is not None else ResumeParserAgent()
    screener_agent = screener if screener is not None else CandidateScreenerAgent()
    ranker_agent = ranker if ranker is not None else CandidateRankerAgent()
    interview_agent = (
        interview_generator if interview_generator is not None else InterviewGeneratorAgent()
    )
    comm_agent = (
        communication_agent if communication_agent is not None else CommunicationAgent()
    )

    app.extensions["jd_analyzer"] = jd_agent
    app.extensions["resume_parser"] = resume_agent
    app.extensions["candidate_screener"] = screener_agent
    app.extensions["candidate_ranker"] = ranker_agent
    app.extensions["interview_generator"] = interview_agent
    app.extensions["communication_agent"] = comm_agent
    app.extensions["hireflow_pipeline"] = (
        pipeline
        if pipeline is not None
        else HireFlowPipeline(
            jd_analyzer=jd_agent,
            resume_parser=resume_agent,
            screener=screener_agent,
            ranker=ranker_agent,
            interview_generator=interview_agent,
            communication_agent=comm_agent,
        )
    )

    limiter.init_app(app)
    app.register_blueprint(web_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(api_bp)

    @app.before_request
    def handle_cors_preflight() -> Optional[tuple[Response, int]]:
        if request.method == "OPTIONS" and request.path.startswith("/api/"):
            return jsonify({"success": True}), 200
        return None

    @app.after_request
    def add_cors_headers(response: Response) -> Response:
        if request.path.startswith("/api/"):
            allowed_origin = os.getenv("FRONTEND_URL", "").strip() or "*"
            response.headers["Access-Control-Allow-Origin"] = allowed_origin
            response.headers["Access-Control-Allow-Headers"] = "Content-Type, Authorization"
            response.headers["Access-Control-Allow-Methods"] = "GET, POST, PATCH, DELETE, OPTIONS"
        return response

    @app.errorhandler(404)
    def handle_not_found(_error: Exception) -> tuple[Response, int]:
        return jsonify({"success": False, "error": "Resource not found."}), 404

    @app.errorhandler(405)
    def handle_method_not_allowed(_error: Exception) -> tuple[Response, int]:
        return jsonify({"success": False, "error": "Method not allowed."}), 405

    @app.errorhandler(415)
    def handle_unsupported_media_type(_error: Exception) -> tuple[Response, int]:
        return jsonify({"success": False, "error": "Content-Type must be application/json."}), 415

    @app.errorhandler(429)
    def handle_rate_limit(_error: Exception) -> tuple[Response, int]:
        return (
            jsonify(
                {"success": False, "error": "Too many requests. Please wait and try again."}
            ),
            429,
        )

    return app
