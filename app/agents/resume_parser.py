"""Resume Parser Agent powered by Google Gemini."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.agents.base import (
    AIServiceError,
    BaseGeminiAgent,
    ConfigurationError,
    HireFlowAgentError,
    InvalidInputError,
    MalformedResponseError,
    normalize_string_field,
    normalize_string_list,
)

ResumeParserError = HireFlowAgentError

SYSTEM_PROMPT = """You are an expert Technical Recruiter and Resume Parser for HireFlow AI.
Your task is to read a candidate's resume text carefully and extract structured information into JSON.

Strict extraction rules:
1. Extract ONLY facts explicitly stated in the resume text.
2. NEVER invent, guess, or infer missing contact info, dates, job titles, companies, degrees, or skills.
3. If a string field is not present in the resume, return an empty string "".
4. If a list field has no entries present in the resume, return an empty list [].
5. Keep extracted items concise, accurate, and faithful to the resume.
6. Return valid JSON matching the requested schema."""


class WorkExperience(BaseModel):
    """Structured work history entry extracted from a resume."""

    model_config = ConfigDict(extra="ignore")

    job_title: str = Field(default="", description="Role or job title held.")
    company: str = Field(default="", description="Employer or organization name.")
    duration: str = Field(default="", description="Employment dates or duration.")
    responsibilities: list[str] = Field(
        default_factory=list,
        description="Key achievements or responsibilities in this role.",
    )

    @field_validator("job_title", "company", "duration", mode="before")
    @classmethod
    def _normalize_string_field(cls, value: Any) -> str:
        return normalize_string_field(value)

    @field_validator("responsibilities", mode="before")
    @classmethod
    def _normalize_list_field(cls, value: Any) -> list[str]:
        return normalize_string_list(value)


class EducationEntry(BaseModel):
    """Structured education entry extracted from a resume."""

    model_config = ConfigDict(extra="ignore")

    degree: str = Field(default="", description="Degree, diploma, or program name.")
    institution: str = Field(default="", description="School, college, or university name.")
    year: str = Field(default="", description="Graduation year or attendance dates.")

    @field_validator("degree", "institution", "year", mode="before")
    @classmethod
    def _normalize_string_field(cls, value: Any) -> str:
        return normalize_string_field(value)


class ParsedResume(BaseModel):
    """Validated structured representation of a parsed candidate resume."""

    model_config = ConfigDict(extra="ignore")

    full_name: str = Field(default="", description="Candidate full name.")
    email: str = Field(default="", description="Candidate email address.")
    phone: str = Field(default="", description="Candidate phone number.")
    location: str = Field(default="", description="Candidate city, state, or country.")
    summary: str = Field(default="", description="Professional summary or objective.")
    total_experience: str = Field(
        default="",
        description="Total years or level of experience if stated.",
    )
    skills: list[str] = Field(
        default_factory=list,
        description="Technical and domain skills listed in the resume.",
    )
    experience: list[WorkExperience] = Field(
        default_factory=list,
        description="Work history entries.",
    )
    education: list[EducationEntry] = Field(
        default_factory=list,
        description="Educational background entries.",
    )
    certifications: list[str] = Field(
        default_factory=list,
        description="Professional certifications or licenses.",
    )
    projects: list[str] = Field(
        default_factory=list,
        description="Notable projects mentioned in the resume.",
    )
    languages: list[str] = Field(
        default_factory=list,
        description="Spoken or written languages mentioned.",
    )

    @field_validator(
        "full_name",
        "email",
        "phone",
        "location",
        "summary",
        "total_experience",
        mode="before",
    )
    @classmethod
    def _normalize_string_field(cls, value: Any) -> str:
        return normalize_string_field(value)

    @field_validator(
        "skills",
        "certifications",
        "projects",
        "languages",
        mode="before",
    )
    @classmethod
    def _normalize_list_field(cls, value: Any) -> list[str]:
        return normalize_string_list(value)

    @field_validator("experience", "education", mode="before")
    @classmethod
    def _normalize_object_list(cls, value: Any) -> list[Any]:
        if value is None:
            return []
        if not isinstance(value, list):
            raise ValueError("Expected a list of objects or null value.")
        return value


class ResumeParserAgent(BaseGeminiAgent):
    """AI agent that extracts structured candidate profiles from resume text."""

    def parse(self, resume_text: str) -> ParsedResume:
        """Parse raw resume text and return validated structured candidate data.

        Args:
            resume_text: Extracted plain text of the candidate resume.

        Returns:
            ParsedResume: Validated Pydantic model containing structured resume fields.

        Raises:
            InvalidInputError: If resume_text is not a non-empty string.
            ConfigurationError: If GEMINI_API_KEY is missing.
            AIServiceError: If the Gemini API call fails.
            MalformedResponseError: If the model output is empty, invalid JSON, or invalid schema.
        """
        if not isinstance(resume_text, str) or not resume_text.strip():
            raise InvalidInputError("resume_text must be a non-empty string.")

        prompt = (
            "Parse the following candidate resume and extract all structured fields.\n\n"
            f"Resume:\n{resume_text.strip()}"
        )

        return self._generate_structured(
            system_instruction=SYSTEM_PROMPT,
            prompt=prompt,
            response_schema=ParsedResume,
            temperature=0.1,
        )


__all__ = [
    "AIServiceError",
    "ConfigurationError",
    "EducationEntry",
    "InvalidInputError",
    "MalformedResponseError",
    "ParsedResume",
    "ResumeParserAgent",
    "ResumeParserError",
    "WorkExperience",
]
