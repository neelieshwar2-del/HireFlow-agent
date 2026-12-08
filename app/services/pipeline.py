"""LangGraph end-to-end orchestration pipeline connecting all 6 HireFlow AI agents."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from typing import Any, Literal, Optional, Sequence, TypedDict, Union

from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel, ConfigDict, Field

from app.agents.base import InvalidInputError
from app.agents.candidate_ranker import (
    MAX_CANDIDATES_PER_BATCH,
    CandidateInput,
    CandidateRankerAgent,
    RankingResult,
)
from app.agents.candidate_screener import CandidateScreenerAgent, ScreeningResult
from app.agents.communication_agent import (
    ALLOWED_TONES,
    CommunicationAgent,
    RecruitmentEmail,
)
from app.agents.interview_generator import (
    MAX_QUESTION_COUNT,
    InterviewGeneratorAgent,
    InterviewPlan,
)
from app.agents.jd_analyzer import JDAnalyzerAgent, JobAnalysis
from app.agents.resume_parser import ParsedResume, ResumeParserAgent

DEFAULT_PIPELINE_QUESTION_COUNT = 5

_DECISION_TO_MESSAGE_TYPE = {
    "shortlisted": "interview_invitation",
    "needs_review": "follow_up",
    "rejected": "rejection",
}


class PipelineResult(BaseModel):
    """Structured output produced by a complete LangGraph HireFlow pipeline run."""

    model_config = ConfigDict(extra="ignore")

    job_analysis: JobAnalysis
    parsed_resumes: dict[str, ParsedResume] = Field(default_factory=dict)
    screening_results: dict[str, ScreeningResult] = Field(default_factory=dict)
    ranking_result: RankingResult
    interview_plans: dict[str, InterviewPlan] = Field(default_factory=dict)
    communications: dict[str, RecruitmentEmail] = Field(default_factory=dict)
    executed_steps: list[str] = Field(default_factory=list)


class HireFlowGraphState(TypedDict):
    """Shared state passed across LangGraph nodes."""

    raw_job_description: Any
    raw_candidates: list[dict[str, str]]
    question_count: int
    tone: str
    job_analysis: dict[str, Any]
    parsed_resumes: dict[str, dict[str, Any]]
    screening_results: dict[str, dict[str, Any]]
    ranking_result: dict[str, Any]
    interview_plans: dict[str, dict[str, Any]]
    communications: dict[str, dict[str, Any]]
    executed_steps: list[str]


def _normalize_pipeline_candidates(
    candidates: Sequence[Union[CandidateInput, str, dict[str, Any]]],
) -> list[dict[str, str]]:
    """Validate and normalize candidate inputs into unique (candidate_id, resume_text) dicts."""
    if not isinstance(candidates, (list, tuple)) or not candidates:
        raise InvalidInputError("candidates must be a non-empty list.")
    if len(candidates) > MAX_CANDIDATES_PER_BATCH:
        raise InvalidInputError(
            f"A maximum of {MAX_CANDIDATES_PER_BATCH} candidates can be processed per pipeline run."
        )

    normalized: list[dict[str, str]] = []
    seen_ids: dict[str, int] = {}

    for idx, item in enumerate(candidates, start=1):
        if isinstance(item, CandidateInput):
            raw_id = item.candidate_id.strip() or f"Candidate {idx}"
            raw_resume = item.resume
        elif isinstance(item, dict) and "resume" in item:
            cid_val = item.get("candidate_id")
            if cid_val is not None and not isinstance(cid_val, str):
                raise InvalidInputError(f"candidates[{idx - 1}].candidate_id must be a string.")
            raw_id = cid_val.strip() if isinstance(cid_val, str) and cid_val.strip() else f"Candidate {idx}"
            raw_resume = item["resume"]
        else:
            raw_id = f"Candidate {idx}"
            raw_resume = item

        if isinstance(raw_resume, BaseModel):
            resume_text = raw_resume.model_dump_json(indent=2)
        elif isinstance(raw_resume, dict):
            if not raw_resume:
                raise InvalidInputError(f"candidates[{idx - 1}] resume object must not be empty.")
            import json

            resume_text = json.dumps(raw_resume, indent=2, ensure_ascii=False)
        elif isinstance(raw_resume, str):
            resume_text = raw_resume.strip()
            if not resume_text:
                raise InvalidInputError(f"candidates[{idx - 1}] resume must not be empty.")
        else:
            raise InvalidInputError(f"candidates[{idx - 1}] resume must be a string or object.")

        count = seen_ids.get(raw_id, 0) + 1
        seen_ids[raw_id] = count
        unique_id = raw_id if count == 1 else f"{raw_id} ({count})"
        normalized.append({"candidate_id": unique_id, "resume_text": resume_text})

    return normalized


class HireFlowPipeline:
    """LangGraph workflow orchestrating Agents 01 through 06 sequentially."""

    def __init__(
        self,
        jd_analyzer: Optional[JDAnalyzerAgent] = None,
        resume_parser: Optional[ResumeParserAgent] = None,
        screener: Optional[CandidateScreenerAgent] = None,
        ranker: Optional[CandidateRankerAgent] = None,
        interview_generator: Optional[InterviewGeneratorAgent] = None,
        communication_agent: Optional[CommunicationAgent] = None,
    ) -> None:
        """Initialize the LangGraph pipeline with optional injected agent instances."""
        self.jd_analyzer = jd_analyzer or JDAnalyzerAgent()
        self.resume_parser = resume_parser or ResumeParserAgent()
        self.screener = screener or CandidateScreenerAgent()
        self.ranker = ranker or CandidateRankerAgent()
        self.interview_generator = interview_generator or InterviewGeneratorAgent()
        self.communication_agent = communication_agent or CommunicationAgent()
        self._graph = self._build_graph()

    def _build_graph(self) -> Any:
        """Construct and compile the LangGraph StateGraph."""
        builder = StateGraph(HireFlowGraphState)
        builder.add_node("analyze_jd", self._node_analyze_jd)
        builder.add_node("parse_resumes", self._node_parse_resumes)
        builder.add_node("screen_candidates", self._node_screen_candidates)
        builder.add_node("rank_candidates", self._node_rank_candidates)
        builder.add_node("generate_interviews", self._node_generate_interviews)
        builder.add_node("draft_communications", self._node_draft_communications)

        builder.add_edge(START, "analyze_jd")
        builder.add_edge("analyze_jd", "parse_resumes")
        builder.add_edge("parse_resumes", "screen_candidates")
        builder.add_edge("screen_candidates", "rank_candidates")
        builder.add_conditional_edges(
            "rank_candidates",
            self._route_after_ranking,
            {
                "generate_interviews": "generate_interviews",
                "draft_communications": "draft_communications",
            },
        )
        builder.add_edge("generate_interviews", "draft_communications")
        builder.add_edge("draft_communications", END)

        return builder.compile()

    def _node_analyze_jd(self, state: HireFlowGraphState) -> dict[str, Any]:
        raw_jd = state["raw_job_description"]
        if isinstance(raw_jd, JobAnalysis):
            analysis = raw_jd
        elif isinstance(raw_jd, dict):
            analysis = JobAnalysis.model_validate(raw_jd)
        else:
            analysis = self.jd_analyzer.analyze(raw_jd)

        return {
            "job_analysis": analysis.model_dump(),
            "executed_steps": [*state.get("executed_steps", []), "analyze_jd"],
        }

    def _node_parse_resumes(self, state: HireFlowGraphState) -> dict[str, Any]:
        entries = state["raw_candidates"]
        parsed: dict[str, dict[str, Any]] = {}
        with ThreadPoolExecutor(max_workers=min(5, len(entries))) as pool:
            futures = {
                entry["candidate_id"]: pool.submit(self.resume_parser.parse, entry["resume_text"])
                for entry in entries
            }
            for cid, fut in futures.items():
                parsed[cid] = fut.result().model_dump()

        return {
            "parsed_resumes": parsed,
            "executed_steps": [*state.get("executed_steps", []), "parse_resumes"],
        }

    def _node_screen_candidates(self, state: HireFlowGraphState) -> dict[str, Any]:
        jd_dict = state["job_analysis"]
        items = list(state["parsed_resumes"].items())
        screened: dict[str, dict[str, Any]] = {}
        with ThreadPoolExecutor(max_workers=min(5, len(items))) as pool:
            futures = {
                cid: pool.submit(self.screener.screen, jd_dict, resume_dict)
                for cid, resume_dict in items
            }
            for cid, fut in futures.items():
                screened[cid] = fut.result().model_dump()

        return {
            "screening_results": screened,
            "executed_steps": [*state.get("executed_steps", []), "screen_candidates"],
        }

    def _node_rank_candidates(self, state: HireFlowGraphState) -> dict[str, Any]:
        jd_dict = state["job_analysis"]
        candidate_inputs = [
            CandidateInput(
                candidate_id=cid,
                resume=resume_dict,
                screening=state["screening_results"].get(cid),
            )
            for cid, resume_dict in state["parsed_resumes"].items()
        ]
        ranking = self.ranker.rank(jd_dict, candidate_inputs)

        return {
            "ranking_result": ranking.model_dump(),
            "executed_steps": [*state.get("executed_steps", []), "rank_candidates"],
        }

    @staticmethod
    def _route_after_ranking(
        state: HireFlowGraphState,
    ) -> Literal["generate_interviews", "draft_communications"]:
        """Only generate interview questions when at least one candidate is not rejected."""
        has_advancing = any(
            res.get("decision") in {"shortlisted", "needs_review"}
            for res in state.get("screening_results", {}).values()
        )
        return "generate_interviews" if has_advancing else "draft_communications"

    def _node_generate_interviews(self, state: HireFlowGraphState) -> dict[str, Any]:
        jd_dict = state["job_analysis"]
        question_count = state.get("question_count", DEFAULT_PIPELINE_QUESTION_COUNT)
        advancing = [
            (cid, screening_dict)
            for cid, screening_dict in state["screening_results"].items()
            if screening_dict.get("decision") in {"shortlisted", "needs_review"}
        ]
        plans: dict[str, dict[str, Any]] = {}
        if advancing:
            with ThreadPoolExecutor(max_workers=min(5, len(advancing))) as pool:
                futures = {
                    cid: pool.submit(
                        self.interview_generator.generate,
                        job_description=jd_dict,
                        resume=state["parsed_resumes"][cid],
                        screening=screening_dict,
                        question_count=question_count,
                    )
                    for cid, screening_dict in advancing
                }
                for cid, fut in futures.items():
                    plans[cid] = fut.result().model_dump()

        return {
            "interview_plans": plans,
            "executed_steps": [*state.get("executed_steps", []), "generate_interviews"],
        }

    def _node_draft_communications(self, state: HireFlowGraphState) -> dict[str, Any]:
        jd_dict = state["job_analysis"]
        tone = state.get("tone", "professional")
        scores_by_id = {
            item["candidate_id"]: item
            for item in state.get("ranking_result", {}).get("ranked_candidates", [])
        }
        items = list(state["parsed_resumes"].items())
        emails: dict[str, dict[str, Any]] = {}
        with ThreadPoolExecutor(max_workers=min(5, len(items))) as pool:
            futures = {}
            for cid, resume_dict in items:
                screening_dict = state["screening_results"].get(cid, {})
                decision = screening_dict.get("decision", "screening_update")
                msg_type = _DECISION_TO_MESSAGE_TYPE.get(decision, "screening_update")
                assessment_ctx = {
                    "screening": screening_dict,
                    "ranking": scores_by_id.get(cid, {}),
                }
                futures[cid] = pool.submit(
                    self.communication_agent.draft,
                    message_type=msg_type,
                    job_description=jd_dict,
                    candidate=resume_dict,
                    assessment=assessment_ctx,
                    tone=tone,
                )
            for cid, fut in futures.items():
                emails[cid] = fut.result().model_dump()

        return {
            "communications": emails,
            "executed_steps": [*state.get("executed_steps", []), "draft_communications"],
        }

    def run(
        self,
        job_description: Union[str, dict[str, Any], JobAnalysis],
        candidates: Sequence[Union[CandidateInput, str, dict[str, Any]]],
        question_count: int = DEFAULT_PIPELINE_QUESTION_COUNT,
        tone: str = "professional",
    ) -> PipelineResult:
        """Execute the full HireFlow AI LangGraph recruitment workflow."""
        if isinstance(job_description, str):
            if not job_description.strip():
                raise InvalidInputError("job_description must not be empty.")
        elif isinstance(job_description, dict):
            if not job_description:
                raise InvalidInputError("job_description object must not be empty.")
        elif not isinstance(job_description, JobAnalysis):
            raise InvalidInputError("job_description must be a non-empty string or object.")

        if (
            isinstance(question_count, bool)
            or not isinstance(question_count, int)
            or question_count < 1
            or question_count > MAX_QUESTION_COUNT
        ):
            raise InvalidInputError(
                f"question_count must be an integer between 1 and {MAX_QUESTION_COUNT}."
            )

        if not isinstance(tone, str) or tone.strip().lower() not in ALLOWED_TONES:
            allowed_t = ", ".join(sorted(ALLOWED_TONES))
            raise InvalidInputError(f"tone must be one of: {allowed_t}.")

        normalized_candidates = _normalize_pipeline_candidates(candidates)

        initial_state: HireFlowGraphState = {
            "raw_job_description": job_description,
            "raw_candidates": normalized_candidates,
            "question_count": question_count,
            "tone": tone.strip().lower(),
            "job_analysis": {},
            "parsed_resumes": {},
            "screening_results": {},
            "ranking_result": {},
            "interview_plans": {},
            "communications": {},
            "executed_steps": [],
        }

        final_state = self._graph.invoke(initial_state)

        return PipelineResult(
            job_analysis=JobAnalysis.model_validate(final_state["job_analysis"]),
            parsed_resumes={
                cid: ParsedResume.model_validate(data)
                for cid, data in final_state["parsed_resumes"].items()
            },
            screening_results={
                cid: ScreeningResult.model_validate(data)
                for cid, data in final_state["screening_results"].items()
            },
            ranking_result=RankingResult.model_validate(final_state["ranking_result"]),
            interview_plans={
                cid: InterviewPlan.model_validate(data)
                for cid, data in final_state.get("interview_plans", {}).items()
            },
            communications={
                cid: RecruitmentEmail.model_validate(data)
                for cid, data in final_state.get("communications", {}).items()
            },
            executed_steps=final_state.get("executed_steps", []),
        )


__all__ = [
    "DEFAULT_PIPELINE_QUESTION_COUNT",
    "HireFlowGraphState",
    "HireFlowPipeline",
    "PipelineResult",
]
