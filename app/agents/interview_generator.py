"""Interview Question Generator Agent powered by Google Gemini."""

from __future__ import annotations

from typing import Any, Literal, Optional, Sequence, Union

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
from app.agents.candidate_screener import ScreeningResult
from app.agents.jd_analyzer import JobAnalysis
from app.agents.resume_parser import ParsedResume

InterviewGeneratorError = HireFlowAgentError

InterviewCategory = Literal[
    "technical",
    "behavioral",
    "system_design",
    "gap_verification",
    "cultural_fit",
]
DifficultyLevel = Literal["easy", "medium", "hard"]

DEFAULT_QUESTION_COUNT = 8
MAX_QUESTION_COUNT = 20

SYSTEM_PROMPT = """You are an expert Technical Interviewer and Hiring Panel Architect for HireFlow AI.
Your task is to generate tailored, role-relevant interview questions in structured JSON based on a job description and optional candidate resume/screening data.

Strict question generation rules:
1. Ground every question in the actual requirements of the job description (and the candidate's background/gaps when provided).
2. NEVER fabricate candidate projects, employers, or skills that are not present in the provided resume.
3. Include a balanced mix of categories where appropriate:
   - "technical": hands-on skills and core domain depth.
   - "system_design": architecture, scalability, or problem-solving scenarios.
   - "behavioral": collaboration, ownership, and past experience.
   - "gap_verification": probing missing mandatory skills or unclear experience from screening.
   - "cultural_fit": communication, adaptability, and team alignment.
4. Use difficulty values strictly from: "easy", "medium", "hard".
5. Provide concise expected_good_answer criteria and a relevant follow_up_question for each item.
6. Return valid JSON matching the requested schema."""


class InterviewQuestion(BaseModel):
    """Single tailored interview question with rubric guidance."""

    model_config = ConfigDict(extra="ignore")

    category: InterviewCategory = Field(
        description="Question category: technical, behavioral, system_design, gap_verification, or cultural_fit.",
    )
    difficulty: DifficultyLevel = Field(
        description="Difficulty level: easy, medium, or hard.",
    )
    question: str = Field(description="The interview question to ask the candidate.")
    skill_targeted: str = Field(
        default="",
        description="Primary skill, competency, or gap targeted by this question.",
    )
    expected_good_answer: str = Field(
        default="",
        description="Key signals and concepts a strong candidate answer should cover.",
    )
    follow_up_question: str = Field(
        default="",
        description="Suggested follow-up prompt to probe deeper.",
    )

    @field_validator("category", "difficulty", mode="before")
    @classmethod
    def _normalize_enum(cls, value: Any) -> str:
        if not isinstance(value, str):
            raise ValueError("Expected a string enum value.")
        return value.strip().lower()

    @field_validator(
        "question",
        "skill_targeted",
        "expected_good_answer",
        "follow_up_question",
        mode="before",
    )
    @classmethod
    def _normalize_string(cls, value: Any) -> str:
        return normalize_string_field(value)

    @field_validator("question")
    @classmethod
    def _require_question(cls, value: str) -> str:
        if not value:
            raise ValueError("question must not be empty.")
        return value


class InterviewPlan(BaseModel):
    """Validated interview plan generated for a role and optional candidate."""

    model_config = ConfigDict(extra="ignore")

    role_title: str = Field(default="", description="Target job role title.")
    candidate_name: str = Field(
        default="",
        description="Candidate name if available from resume, otherwise empty.",
    )
    interview_focus: list[str] = Field(
        default_factory=list,
        description="Primary competency themes and gaps to evaluate.",
    )
    questions: list[InterviewQuestion] = Field(
        description="Tailored list of interview questions.",
    )
    evaluation_rubric: list[str] = Field(
        default_factory=list,
        description="Overall evaluation criteria for interviewers.",
    )

    @field_validator("role_title", "candidate_name", mode="before")
    @classmethod
    def _normalize_string(cls, value: Any) -> str:
        return normalize_string_field(value)

    @field_validator("interview_focus", "evaluation_rubric", mode="before")
    @classmethod
    def _normalize_list(cls, value: Any) -> list[str]:
        return normalize_string_list(value)

    @field_validator("questions", mode="before")
    @classmethod
    def _require_questions(cls, value: Any) -> list[Any]:
        if not isinstance(value, list) or not value:
            raise ValueError("questions must be a non-empty list.")
        return value


class InterviewGeneratorAgent(BaseGeminiAgent):
    """AI agent that generates tailored interview plans and questions."""

    def generate(
        self,
        job_description: Union[str, dict[str, Any], JobAnalysis],
        resume: Optional[Union[str, dict[str, Any], ParsedResume]] = None,
        screening: Optional[Union[str, dict[str, Any], ScreeningResult]] = None,
        focus_areas: Optional[Union[str, Sequence[str]]] = None,
        question_count: int = DEFAULT_QUESTION_COUNT,
    ) -> InterviewPlan:
        """Generate structured interview questions tailored to the JD and candidate.

        Args:
            job_description: Raw JD text, dict, or JobAnalysis model.
            resume: Optional candidate resume text, dict, or ParsedResume model.
            screening: Optional screening output from Agent 03.
            focus_areas: Optional topics or skills to emphasize.
            question_count: Desired number of questions (1 to 20).

        Returns:
            InterviewPlan: Validated structured interview questions and rubric.
        """
        formatted_jd = format_text_or_model_input(job_description, "job_description")

        if (
            isinstance(question_count, bool)
            or not isinstance(question_count, int)
            or question_count < 1
            or question_count > MAX_QUESTION_COUNT
        ):
            raise InvalidInputError(
                f"question_count must be an integer between 1 and {MAX_QUESTION_COUNT}."
            )

        sections: list[str] = [
            f"Generate {question_count} structured interview questions for the role below.",
            f"Job Description:\n{formatted_jd}",
        ]

        if resume is not None:
            formatted_resume = format_text_or_model_input(resume, "resume")
            sections.append(f"Candidate Resume:\n{formatted_resume}")

        if screening is not None:
            formatted_screening = format_text_or_model_input(screening, "screening")
            sections.append(f"Screening Assessment:\n{formatted_screening}")

        if focus_areas is not None:
            if isinstance(focus_areas, str):
                cleaned_focus = focus_areas.strip()
                if cleaned_focus:
                    sections.append(f"Requested Focus Areas:\n{cleaned_focus}")
            elif isinstance(focus_areas, (list, tuple)):
                cleaned_items = [str(item).strip() for item in focus_areas if str(item).strip()]
                if cleaned_items:
                    sections.append("Requested Focus Areas:\n" + ", ".join(cleaned_items))
            else:
                raise InvalidInputError("focus_areas must be a string or list of strings.")

        prompt = "\n\n".join(sections)

        return self._generate_structured(
            system_instruction=SYSTEM_PROMPT,
            prompt=prompt,
            response_schema=InterviewPlan,
            temperature=0.2,
        )


__all__ = [
    "AIServiceError",
    "ConfigurationError",
    "DEFAULT_QUESTION_COUNT",
    "DifficultyLevel",
    "InterviewCategory",
    "InterviewGeneratorAgent",
    "InterviewGeneratorError",
    "InterviewPlan",
    "InterviewQuestion",
    "InvalidInputError",
    "MAX_QUESTION_COUNT",
    "MalformedResponseError",
]
