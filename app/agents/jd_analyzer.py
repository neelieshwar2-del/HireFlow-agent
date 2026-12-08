"""Job Description (JD) Analyzer Agent powered by Google Gemini."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.agents.base import (
    AIServiceError,
    BaseGeminiAgent,
    ConfigurationError,
    DEFAULT_GEMINI_MODEL,
    HireFlowAgentError,
    InvalidInputError,
    MalformedResponseError,
    normalize_string_field,
    normalize_string_list,
    strip_markdown_fences as _strip_markdown_fences,
)

JDAnalyzerError = HireFlowAgentError

SYSTEM_PROMPT = """You are an expert Technical Recruiter and Job Description Analyzer for HireFlow AI.
Your task is to read a job description carefully and extract structured information into JSON.

Strict extraction rules:
1. Extract ONLY facts explicitly stated or directly supported by the job description.
2. NEVER invent, guess, or assume missing information (such as location, salary, degree, experience, or employment type).
3. Distinguish carefully between:
   - mandatory_skills: required, must-have, or core technical/domain skills.
   - preferred_skills: nice-to-have, bonus, plus, or preferred skills.
4. If a string field is not mentioned in the job description, return an empty string "".
5. If a list field has no items mentioned in the job description, return an empty list [].
6. Keep extracted items concise, clear, and faithful to the original text.
7. Return valid JSON matching the requested schema."""


class JobAnalysis(BaseModel):
    """Validated structured representation of an analyzed job description."""

    model_config = ConfigDict(extra="ignore")

    job_title: str = Field(
        default="",
        description="The job title or role name.",
    )
    experience: str = Field(
        default="",
        description="Required years or level of experience.",
    )
    mandatory_skills: list[str] = Field(
        default_factory=list,
        description="Mandatory technical and core skills required for the role.",
    )
    preferred_skills: list[str] = Field(
        default_factory=list,
        description="Preferred or nice-to-have skills.",
    )
    responsibilities: list[str] = Field(
        default_factory=list,
        description="Key duties and day-to-day responsibilities.",
    )
    education: str = Field(
        default="",
        description="Educational qualifications required or stated.",
    )
    employment_type: str = Field(
        default="",
        description="Employment type (e.g., Full-time, Part-time, Contract, Internship).",
    )
    location: str = Field(
        default="",
        description="Job location or work arrangement (e.g., Remote, Hybrid, City/Country).",
    )
    additional_requirements: list[str] = Field(
        default_factory=list,
        description="Additional requirements such as certifications, languages, travel, or clearance.",
    )

    @field_validator(
        "job_title",
        "experience",
        "education",
        "employment_type",
        "location",
        mode="before",
    )
    @classmethod
    def _normalize_string_field(cls, value: Any) -> str:
        return normalize_string_field(value)

    @field_validator(
        "mandatory_skills",
        "preferred_skills",
        "responsibilities",
        "additional_requirements",
        mode="before",
    )
    @classmethod
    def _normalize_list_field(cls, value: Any) -> list[str]:
        return normalize_string_list(value)


class JDAnalyzerAgent(BaseGeminiAgent):
    """AI agent that extracts structured requirements from job descriptions using Gemini."""

    def analyze(self, job_description: str) -> JobAnalysis:
        """Analyze a raw job description and return validated structured data.

        Args:
            job_description: The full text of the job description.

        Returns:
            JobAnalysis: Validated Pydantic model containing extracted job fields.

        Raises:
            InvalidInputError: If job_description is not a non-empty string.
            ConfigurationError: If GEMINI_API_KEY is missing.
            AIServiceError: If the Gemini API call fails.
            MalformedResponseError: If the model output is empty, invalid JSON, or invalid schema.
        """
        if not isinstance(job_description, str) or not job_description.strip():
            raise InvalidInputError("job_description must be a non-empty string.")

        prompt = (
            "Analyze the following job description and extract all structured fields.\n\n"
            f"Job Description:\n{job_description.strip()}"
        )

        return self._generate_structured(
            system_instruction=SYSTEM_PROMPT,
            prompt=prompt,
            response_schema=JobAnalysis,
            temperature=0.1,
        )


__all__ = [
    "AIServiceError",
    "ConfigurationError",
    "DEFAULT_GEMINI_MODEL",
    "InvalidInputError",
    "JDAnalyzerAgent",
    "JDAnalyzerError",
    "JobAnalysis",
    "MalformedResponseError",
    "_strip_markdown_fences",
]
