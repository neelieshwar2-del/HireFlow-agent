"""Recruitment Communication Agent powered by Google Gemini."""

from __future__ import annotations

from typing import Any, Literal, Optional, Union

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.agents.base import (
    AIServiceError,
    BaseGeminiAgent,
    ConfigurationError,
    HireFlowAgentError,
    InvalidInputError,
    MalformedResponseError,
    format_text_or_model_input,
    normalize_string_field,
    normalize_string_list,
)
from app.agents.candidate_ranker import CandidateScore, RankingResult
from app.agents.candidate_screener import ScreeningResult
from app.agents.jd_analyzer import JobAnalysis
from app.agents.resume_parser import ParsedResume

CommunicationAgentError = HireFlowAgentError

MessageType = Literal[
    "interview_invitation",
    "rejection",
    "offer",
    "follow_up",
    "screening_update",
]
CommunicationTone = Literal["professional", "warm", "concise"]

ALLOWED_MESSAGE_TYPES = {
    "interview_invitation",
    "rejection",
    "offer",
    "follow_up",
    "screening_update",
}
ALLOWED_TONES = {"professional", "warm", "concise"}

SYSTEM_PROMPT = """You are an expert Talent Acquisition Coordinator and Recruitment Communication Agent for HireFlow AI.
Your task is to draft clear, respectful, accurate candidate communication emails in structured JSON.

Strict communication rules:
1. Ground the email ONLY in facts present in the provided job description, candidate details, assessment, and custom notes.
2. NEVER invent interview dates, meeting links, salary amounts, team names, or interviewer names that were not provided. If scheduling or offer specifics are missing, use clear placeholders such as [Date/Time] or [Meeting Link].
3. Match the requested message_type and tone:
   - "interview_invitation": invite candidate to the next interview round with clear next steps.
   - "rejection": polite, empathetic, respectful decline without exposing internal scoring numbers or sensitive notes.
   - "offer": enthusiastic conditional/formal offer communication referencing only provided details.
   - "follow_up": request clarification or additional information on gaps/availability.
   - "screening_update": neutral status update on application review.
4. Populate recipient_name and recipient_email from candidate details if present, otherwise return "".
5. Return valid JSON matching the requested schema."""


class RecruitmentEmail(BaseModel):
    """Validated structured recruitment email output."""

    model_config = ConfigDict(extra="ignore")

    message_type: MessageType = Field(description="Type of candidate communication.")
    recipient_name: str = Field(default="", description="Candidate full name if available.")
    recipient_email: str = Field(default="", description="Candidate email if available.")
    subject: str = Field(description="Clear, professional email subject line.")
    body: str = Field(description="Complete email body ready to send.")
    call_to_action: str = Field(
        default="",
        description="Expected next action from the candidate, if any.",
    )
    key_points_included: list[str] = Field(
        default_factory=list,
        description="Summary of factual points covered in the message.",
    )

    @field_validator("message_type", mode="before")
    @classmethod
    def _normalize_message_type(cls, value: Any) -> str:
        if not isinstance(value, str):
            raise ValueError("message_type must be a string.")
        return value.strip().lower()

    @field_validator(
        "recipient_name",
        "recipient_email",
        "subject",
        "body",
        "call_to_action",
        mode="before",
    )
    @classmethod
    def _normalize_string(cls, value: Any) -> str:
        return normalize_string_field(value)

    @field_validator("subject", "body")
    @classmethod
    def _require_non_empty(cls, value: str) -> str:
        if not value:
            raise ValueError("Email subject and body must not be empty.")
        return value

    @field_validator("key_points_included", mode="before")
    @classmethod
    def _normalize_list(cls, value: Any) -> list[str]:
        return normalize_string_list(value)


class CommunicationAgent(BaseGeminiAgent):
    """AI agent that drafts tailored candidate recruitment communications."""

    def draft(
        self,
        message_type: str,
        job_description: Union[str, dict[str, Any], JobAnalysis],
        candidate: Union[str, dict[str, Any], ParsedResume],
        assessment: Optional[
            Union[str, dict[str, Any], ScreeningResult, CandidateScore, RankingResult]
        ] = None,
        tone: str = "professional",
        custom_notes: Optional[str] = None,
    ) -> RecruitmentEmail:
        """Draft a candidate email for a specific recruitment stage.

        Args:
            message_type: One of interview_invitation, rejection, offer, follow_up, screening_update.
            job_description: Raw JD text, dict, or JobAnalysis model.
            candidate: Candidate resume text, dict, or ParsedResume model.
            assessment: Optional screening or scoring result context.
            tone: Desired tone (professional, warm, or concise).
            custom_notes: Optional recruiter notes (e.g., interview window, role specifics).

        Returns:
            RecruitmentEmail: Validated email subject, body, and metadata.
        """
        if not isinstance(message_type, str) or message_type.strip().lower() not in ALLOWED_MESSAGE_TYPES:
            allowed = ", ".join(sorted(ALLOWED_MESSAGE_TYPES))
            raise InvalidInputError(f"message_type must be one of: {allowed}.")
        normalized_type = message_type.strip().lower()

        if not isinstance(tone, str) or tone.strip().lower() not in ALLOWED_TONES:
            allowed_t = ", ".join(sorted(ALLOWED_TONES))
            raise InvalidInputError(f"tone must be one of: {allowed_t}.")
        normalized_tone = tone.strip().lower()

        formatted_jd = format_text_or_model_input(job_description, "job_description")
        formatted_candidate = format_text_or_model_input(candidate, "candidate")

        sections: list[str] = [
            f"Draft a '{normalized_type}' recruitment email with a '{normalized_tone}' tone.",
            f"Job Description:\n{formatted_jd}",
            f"Candidate Details:\n{formatted_candidate}",
        ]

        if assessment is not None:
            formatted_assessment = format_text_or_model_input(assessment, "assessment")
            sections.append(f"Screening / Ranking Context:\n{formatted_assessment}")

        if custom_notes is not None:
            if not isinstance(custom_notes, str):
                raise InvalidInputError("custom_notes must be a string.")
            if custom_notes.strip():
                sections.append(f"Recruiter Notes:\n{custom_notes.strip()}")

        prompt = "\n\n".join(sections)

        result = self._generate_structured(
            system_instruction=SYSTEM_PROMPT,
            prompt=prompt,
            response_schema=RecruitmentEmail,
            temperature=0.2,
        )

        # Ensure returned message_type matches the requested communication stage.
        return result.model_copy(update={"message_type": normalized_type})


__all__ = [
    "AIServiceError",
    "ALLOWED_MESSAGE_TYPES",
    "ALLOWED_TONES",
    "CommunicationAgent",
    "CommunicationAgentError",
    "CommunicationTone",
    "ConfigurationError",
    "InvalidInputError",
    "MalformedResponseError",
    "MessageType",
    "RecruitmentEmail",
]
