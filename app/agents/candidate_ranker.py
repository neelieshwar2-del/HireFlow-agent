"""Candidate Scoring and Ranking Agent powered by Google Gemini."""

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

CandidateRankerError = HireFlowAgentError

RecommendationTier = Literal["strong_hire", "consider", "weak_fit"]

MAX_CANDIDATES_PER_BATCH = 20

SYSTEM_PROMPT = """You are an expert Technical Recruiter and Candidate Scoring & Ranking Agent for HireFlow AI.
Your task is to score and rank one or more candidates objectively against a job description in JSON.

Strict scoring and ranking rules:
1. Score each candidate ONLY on evidence present in their resume (and optional screening output) relative to the job description.
2. NEVER invent skills, degrees, companies, or years of experience.
3. Use a 0-100 integer scale for:
   - overall_score: holistic weighted fit for the role (0-100).
   - skills_score: coverage of mandatory and preferred technical/domain skills (0-100).
   - experience_score: relevance and depth of experience vs role requirements (0-100).
   - education_score: alignment with stated education requirements; if no education requirement is stated in the JD, score fairly based on relevance without penalizing (0-100).
4. Set recommendation:
   - "strong_hire": high match across mandatory skills and experience.
   - "consider": partial match or minor gaps worth interviewing/reviewing.
   - "weak_fit": missing core mandatory skills or major experience mismatch.
5. Preserve each candidate's exact candidate_id as provided in the input.
6. Order ranked_candidates from highest overall_score to lowest, and set rank starting at 1.
7. Return valid JSON matching the requested schema."""


def _validate_score(value: Any) -> int:
    """Validate that a score is a non-boolean integer within 0..100."""
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError("Score must be an integer between 0 and 100.")
    if value < 0 or value > 100:
        raise ValueError("Score must be between 0 and 100.")
    return value


class CandidateInput(BaseModel):
    """Input wrapper representing a candidate to be scored and ranked."""

    model_config = ConfigDict(extra="ignore")

    candidate_id: str = Field(
        default="",
        description="Identifier or display name for the candidate.",
    )
    resume: Union[str, dict[str, Any], ParsedResume] = Field(
        description="Candidate resume text, structured dict, or ParsedResume model.",
    )
    screening: Optional[Union[str, dict[str, Any], ScreeningResult]] = Field(
        default=None,
        description="Optional screening output from Agent 03.",
    )


class CandidateScore(BaseModel):
    """Validated scoring breakdown for a single candidate."""

    model_config = ConfigDict(extra="ignore")

    rank: int = Field(default=1, ge=1, description="1-based ranking position.")
    candidate_id: str = Field(description="Candidate identifier or name.")
    overall_score: int = Field(description="Overall fit score from 0 to 100.")
    skills_score: int = Field(description="Technical/domain skills match score from 0 to 100.")
    experience_score: int = Field(description="Experience alignment score from 0 to 100.")
    education_score: int = Field(description="Education alignment score from 0 to 100.")
    recommendation: RecommendationTier = Field(
        description="Hiring tier recommendation: strong_hire, consider, or weak_fit.",
    )
    key_highlights: list[str] = Field(
        default_factory=list,
        description="Strongest matching qualifications for this candidate.",
    )
    deductions: list[str] = Field(
        default_factory=list,
        description="Gaps or missing criteria that reduced the score.",
    )
    rationale: str = Field(
        default="",
        description="Concise factual justification for the score and rank.",
    )

    @field_validator("candidate_id", "rationale", mode="before")
    @classmethod
    def _normalize_string_field(cls, value: Any) -> str:
        return normalize_string_field(value)

    @field_validator("candidate_id")
    @classmethod
    def _require_candidate_id(cls, value: str) -> str:
        if not value:
            raise ValueError("candidate_id must not be empty.")
        return value

    @field_validator(
        "overall_score",
        "skills_score",
        "experience_score",
        "education_score",
        mode="before",
    )
    @classmethod
    def _check_score_range(cls, value: Any) -> int:
        return _validate_score(value)

    @field_validator("rank", mode="before")
    @classmethod
    def _check_rank(cls, value: Any) -> int:
        if value is None:
            return 1
        if isinstance(value, bool) or not isinstance(value, int) or value < 1:
            raise ValueError("rank must be a positive integer.")
        return value

    @field_validator("recommendation", mode="before")
    @classmethod
    def _normalize_recommendation(cls, value: Any) -> str:
        if not isinstance(value, str):
            raise ValueError("recommendation must be a string.")
        return value.strip().lower()

    @field_validator("key_highlights", "deductions", mode="before")
    @classmethod
    def _normalize_list_field(cls, value: Any) -> list[str]:
        return normalize_string_list(value)


class RankingResult(BaseModel):
    """Validated scoring and ranking report across all submitted candidates."""

    model_config = ConfigDict(extra="ignore")

    ranked_candidates: list[CandidateScore] = Field(
        description="Candidates ordered from highest overall score to lowest.",
    )
    top_candidate: str = Field(
        default="",
        description="candidate_id of the highest-ranked candidate.",
    )
    comparison_summary: str = Field(
        default="",
        description="Brief comparative summary across the evaluated candidates.",
    )

    @field_validator("top_candidate", "comparison_summary", mode="before")
    @classmethod
    def _normalize_string_field(cls, value: Any) -> str:
        return normalize_string_field(value)

    @field_validator("ranked_candidates", mode="before")
    @classmethod
    def _require_candidates(cls, value: Any) -> list[Any]:
        if not isinstance(value, list) or not value:
            raise ValueError("ranked_candidates must be a non-empty list.")
        return value


def _derive_candidate_id(raw_resume: Any, fallback_index: int) -> str:
    """Infer a sensible candidate label from a resume object or assign a numbered fallback."""
    if isinstance(raw_resume, ParsedResume) and raw_resume.full_name.strip():
        return raw_resume.full_name.strip()
    if isinstance(raw_resume, dict):
        name = raw_resume.get("full_name")
        if isinstance(name, str) and name.strip():
            return name.strip()
    return f"Candidate {fallback_index}"


def _normalize_candidate_entries(
    candidates: Sequence[Union[CandidateInput, str, dict[str, Any], ParsedResume]],
) -> list[tuple[str, str, Optional[str]]]:
    """Validate candidate list and normalize each entry into (id, resume_str, screening_str)."""
    if not isinstance(candidates, (list, tuple)) or not candidates:
        raise InvalidInputError("candidates must be a non-empty list.")

    if len(candidates) > MAX_CANDIDATES_PER_BATCH:
        raise InvalidInputError(
            f"A maximum of {MAX_CANDIDATES_PER_BATCH} candidates can be ranked per request."
        )

    normalized: list[tuple[str, str, Optional[str]]] = []
    for idx, item in enumerate(candidates, start=1):
        field_prefix = f"candidates[{idx - 1}]"
        if isinstance(item, CandidateInput):
            cid = item.candidate_id.strip() or _derive_candidate_id(item.resume, idx)
            resume_str = format_text_or_model_input(item.resume, f"{field_prefix}.resume")
            screening_str = (
                format_text_or_model_input(item.screening, f"{field_prefix}.screening")
                if item.screening is not None
                else None
            )
        elif isinstance(item, dict) and "resume" in item:
            raw_cid = item.get("candidate_id")
            if raw_cid is not None and not isinstance(raw_cid, str):
                raise InvalidInputError(f"{field_prefix}.candidate_id must be a string.")
            cid = (
                raw_cid.strip()
                if isinstance(raw_cid, str) and raw_cid.strip()
                else _derive_candidate_id(item["resume"], idx)
            )
            resume_str = format_text_or_model_input(item["resume"], f"{field_prefix}.resume")
            raw_screening = item.get("screening")
            screening_str = (
                format_text_or_model_input(raw_screening, f"{field_prefix}.screening")
                if raw_screening is not None
                else None
            )
        else:
            cid = _derive_candidate_id(item, idx)
            resume_str = format_text_or_model_input(item, field_prefix)
            screening_str = None

        normalized.append((cid, resume_str, screening_str))

    return normalized


class CandidateRankerAgent(BaseGeminiAgent):
    """AI agent that scores and ranks candidates against a job description."""

    def rank(
        self,
        job_description: Union[str, dict[str, Any], JobAnalysis],
        candidates: Sequence[Union[CandidateInput, str, dict[str, Any], ParsedResume]],
    ) -> RankingResult:
        """Score and rank one or more candidates against a job description.

        Args:
            job_description: Raw JD text, structured dict, or JobAnalysis model.
            candidates: Non-empty sequence of resumes or CandidateInput objects.

        Returns:
            RankingResult: Validated scores ordered from highest overall_score to lowest.

        Raises:
            InvalidInputError: If job_description or candidates are invalid or empty.
            ConfigurationError: If GEMINI_API_KEY is missing.
            AIServiceError: If the Gemini API call fails.
            MalformedResponseError: If the model output is empty, invalid JSON, or invalid schema.
        """
        formatted_jd = format_text_or_model_input(job_description, "job_description")
        normalized_candidates = _normalize_candidate_entries(candidates)

        candidate_blocks: list[str] = []
        for cid, resume_str, screening_str in normalized_candidates:
            block = f"--- Candidate: {cid} ---\nResume:\n{resume_str}"
            if screening_str is not None:
                block += f"\n\nScreening Assessment:\n{screening_str}"
            candidate_blocks.append(block)

        prompt = (
            "Score and rank every candidate below against the job description.\n\n"
            f"Job Description:\n{formatted_jd}\n\n"
            "Candidates:\n" + "\n\n".join(candidate_blocks)
        )

        result = self._generate_structured(
            system_instruction=SYSTEM_PROMPT,
            prompt=prompt,
            response_schema=RankingResult,
            temperature=0.1,
        )

        # Enforce deterministic descending rank order matching scores.
        sorted_candidates = sorted(
            result.ranked_candidates,
            key=lambda c: (-c.overall_score, -c.skills_score, -c.experience_score),
        )
        ranked_with_positions = [
            cand.model_copy(update={"rank": idx})
            for idx, cand in enumerate(sorted_candidates, start=1)
        ]
        top_candidate = ranked_with_positions[0].candidate_id if ranked_with_positions else ""

        return result.model_copy(
            update={
                "ranked_candidates": ranked_with_positions,
                "top_candidate": top_candidate,
            }
        )


__all__ = [
    "AIServiceError",
    "CandidateInput",
    "CandidateRankerAgent",
    "CandidateRankerError",
    "CandidateScore",
    "ConfigurationError",
    "InvalidInputError",
    "MAX_CANDIDATES_PER_BATCH",
    "MalformedResponseError",
    "RankingResult",
    "RecommendationTier",
]
