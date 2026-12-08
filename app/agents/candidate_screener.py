"""Candidate Screening Agent powered by Google Gemini."""

from __future__ import annotations

import json
from typing import Any, Literal, Union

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
from app.agents.jd_analyzer import JobAnalysis
from app.agents.resume_parser import ParsedResume

CandidateScreenerError = HireFlowAgentError

ScreeningDecision = Literal["shortlisted", "needs_review", "rejected"]

SYSTEM_PROMPT = """You are an expert Technical Recruiter and Candidate Screening Agent for HireFlow AI.
Your task is to evaluate a candidate's resume against a job description and produce an objective screening assessment in JSON.

Strict screening rules:
1. Base your evaluation ONLY on facts explicitly stated in the job description and the candidate resume.
2. NEVER invent skills, experience, education, or qualifications that are not present in the resume.
3. Compare candidate skills against mandatory and preferred skills from the job description:
   - matched_mandatory_skills: mandatory skills clearly present in the resume.
   - missing_mandatory_skills: mandatory skills required by the JD that are missing from the resume.
   - matched_preferred_skills: preferred/nice-to-have skills present in the resume.
4. Set decision according to requirement fit:
   - "shortlisted": candidate meets mandatory skills, experience, and core qualifications.
   - "needs_review": candidate partially meets requirements or key details are unclear/missing.
   - "rejected": candidate lacks multiple core mandatory requirements or clearly fails baseline eligibility.
5. Set eligible to true only when baseline mandatory requirements are satisfied (or mostly satisfied for needs_review if no hard disqualifier), and false otherwise.
6. If experience or education alignment cannot be determined, state that clearly without guessing.
7. Return valid JSON matching the requested schema."""


class ScreeningResult(BaseModel):
    """Validated structured screening evaluation for a candidate against a job."""

    model_config = ConfigDict(extra="ignore")

    decision: ScreeningDecision = Field(
        description="Screening recommendation: shortlisted, needs_review, or rejected.",
    )
    eligible: bool = Field(
        description="Whether the candidate meets baseline mandatory eligibility criteria.",
    )
    experience_match: str = Field(
        default="",
        description="Assessment of candidate experience compared to job requirements.",
    )
    education_match: str = Field(
        default="",
        description="Assessment of candidate education compared to job requirements.",
    )
    matched_mandatory_skills: list[str] = Field(
        default_factory=list,
        description="Mandatory job skills found in the candidate resume.",
    )
    missing_mandatory_skills: list[str] = Field(
        default_factory=list,
        description="Mandatory job skills missing from the candidate resume.",
    )
    matched_preferred_skills: list[str] = Field(
        default_factory=list,
        description="Preferred job skills found in the candidate resume.",
    )
    strengths: list[str] = Field(
        default_factory=list,
        description="Key candidate strengths relevant to the role.",
    )
    gaps_or_concerns: list[str] = Field(
        default_factory=list,
        description="Missing requirements, experience gaps, or areas needing verification.",
    )
    summary: str = Field(
        default="",
        description="Concise factual summary explaining the screening decision.",
    )

    @field_validator("decision", mode="before")
    @classmethod
    def _normalize_decision(cls, value: Any) -> str:
        if not isinstance(value, str):
            raise ValueError("decision must be a string.")
        return value.strip().lower()

    @field_validator("eligible", mode="before")
    @classmethod
    def _validate_strict_bool(cls, value: Any) -> bool:
        if not isinstance(value, bool):
            raise ValueError("eligible must be a boolean.")
        return value

    @field_validator("experience_match", "education_match", "summary", mode="before")
    @classmethod
    def _normalize_string_field(cls, value: Any) -> str:
        return normalize_string_field(value)

    @field_validator(
        "matched_mandatory_skills",
        "missing_mandatory_skills",
        "matched_preferred_skills",
        "strengths",
        "gaps_or_concerns",
        mode="before",
    )
    @classmethod
    def _normalize_list_field(cls, value: Any) -> list[str]:
        return normalize_string_list(value)


class CandidateScreenerAgent(BaseGeminiAgent):
    """AI agent that screens a candidate resume against a job description."""

    def screen(
        self,
        job_description: Union[str, dict[str, Any], JobAnalysis],
        resume: Union[str, dict[str, Any], ParsedResume],
    ) -> ScreeningResult:
        """Screen a candidate resume against a job description.

        Args:
            job_description: Raw JD text, structured dict, or JobAnalysis model.
            resume: Raw resume text, structured dict, or ParsedResume model.

        Returns:
            ScreeningResult: Validated screening decision and alignment breakdown.

        Raises:
            InvalidInputError: If job_description or resume is empty or invalid.
            ConfigurationError: If GEMINI_API_KEY is missing.
            AIServiceError: If the Gemini API call fails.
            MalformedResponseError: If the model output is empty, invalid JSON, or invalid schema.
        """
        formatted_jd = format_text_or_model_input(job_description, "job_description")
        formatted_resume = format_text_or_model_input(resume, "resume")

        prompt = (
            "Evaluate the following candidate resume against the job description and return "
            "the structured screening assessment.\n\n"
            f"Job Description:\n{formatted_jd}\n\n"
            f"Candidate Resume:\n{formatted_resume}"
        )

        return self._generate_structured(
            system_instruction=SYSTEM_PROMPT,
            prompt=prompt,
            response_schema=ScreeningResult,
            temperature=0.1,
        )


__all__ = [
    "AIServiceError",
    "CandidateScreenerAgent",
    "CandidateScreenerError",
    "ConfigurationError",
    "InvalidInputError",
    "MalformedResponseError",
    "ScreeningDecision",
    "ScreeningResult",
]
