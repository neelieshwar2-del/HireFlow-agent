import React, { useEffect, useRef, useState } from "react";
import {
  CheckCircle2,
  FileUp,
  Loader2,
  Plus,
  SkipForward,
  Trash2,
  Users,
  Workflow,
  X,
} from "lucide-react";
import {
  ApiError,
  MAX_CANDIDATES_PER_BATCH,
  runPipeline,
  tryParseJsonObject,
  validateResumeFile,
} from "../api/client";
import {
  InterviewPlanView,
  JobAnalysisView,
  ParsedResumeView,
  RecruitmentEmailView,
  ScreeningResultView,
} from "../components/AgentResultViews";
import Badge from "../components/Badge";
import ErrorAlert from "../components/ErrorAlert";
import JDField from "../components/JDField";
import JsonDrawer from "../components/JsonDrawer";
import { useSession } from "../context/SessionContext";

const GRAPH_NODES = [
  { id: "analyze_jd", label: "01 Analyze JD" },
  { id: "parse_resumes", label: "02 Parse Resumes" },
  { id: "screen_candidates", label: "03 Screen" },
  { id: "rank_candidates", label: "04 Score & Rank" },
  { id: "generate_interviews", label: "05 Interview Qs" },
  { id: "draft_communications", label: "06 Draft Emails" },
];

function createCandidateRow(idx) {
  return {
    uid: `pipe_${Date.now()}_${Math.random().toString(36).slice(2, 7)}`,
    candidate_id: `Candidate ${idx}`,
    resume: "",
  };
}

export default function PipelinePage() {
  const { session, draftPrefill, setPipelineResult } = useSession();
  const [jdText, setJdText] = useState(
    session.jobAnalysis
      ? JSON.stringify(session.jobAnalysis, null, 2)
      : session.jobDescriptionRaw || ""
  );
  const [cards, setCards] = useState([createCandidateRow(1)]);
  const [files, setFiles] = useState([]);
  const fileInputRef = useRef(null);
  const [questionCount, setQuestionCount] = useState(5);
  const [tone, setTone] = useState("professional");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [selectedCandidateId, setSelectedCandidateId] = useState("");
  const [detailTab, setDetailTab] = useState("score"); // score | screen | profile | interview | email
  const [showJdSummary, setShowJdSummary] = useState(false);

  const importSessionCandidates = () => {
    if (!session.candidates.length) return;
    setCards(
      session.candidates.slice(0, MAX_CANDIDATES_PER_BATCH).map((c) => ({
        uid: c.id,
        candidate_id: c.name,
        resume: c.parsedResume ? JSON.stringify(c.parsedResume, null, 2) : c.rawText || "",
      }))
    );
  };

  useEffect(() => {
    const prefill = draftPrefill.pipeline;
    if (prefill?.useActiveJD && session.jobAnalysis) {
      setJdText(JSON.stringify(session.jobAnalysis, null, 2));
    }
  }, [draftPrefill.pipeline]);

  useEffect(() => {
    const firstRanked = session.pipelineResult?.ranking_result?.ranked_candidates?.[0]?.candidate_id;
    if (firstRanked) {
      setSelectedCandidateId(firstRanked);
    }
  }, [session.pipelineResult]);

  const handleFilesSelect = (e) => {
    const selected = Array.from(e.target.files || []);
    for (const f of selected) {
      const err = validateResumeFile(f);
      if (err) {
        setError(new ApiError(`${f.name}: ${err}`, 400));
        e.target.value = "";
        return;
      }
    }
    setError(null);
    setFiles((prev) => [...prev, ...selected].slice(0, MAX_CANDIDATES_PER_BATCH));
    e.target.value = "";
  };

  const handleRun = async () => {
    if (!jdText.trim()) {
      setError(new ApiError("Please provide a job description.", 400));
      return;
    }
    const filledCards = cards.filter((c) => c.resume.trim());
    const totalCount = files.length + filledCards.length;
    if (totalCount === 0) {
      setError(new ApiError("Provide at least one candidate (text/JSON or uploaded file).", 400));
      return;
    }
    if (totalCount > MAX_CANDIDATES_PER_BATCH) {
      setError(
        new ApiError(
          `A maximum of ${MAX_CANDIDATES_PER_BATCH} candidates can be processed per pipeline run.`,
          400
        )
      );
      return;
    }
    const parsedCount = Number(questionCount);
    if (!Number.isInteger(parsedCount) || parsedCount < 1 || parsedCount > 20) {
      setError(new ApiError("question_count must be an integer between 1 and 20.", 400));
      return;
    }

    const candidatesPayload = filledCards.map((c, idx) => ({
      candidate_id: c.candidate_id.trim() || `Candidate ${idx + 1}`,
      resume: tryParseJsonObject(c.resume),
    }));

    setLoading(true);
    setError(null);
    try {
      const data = await runPipeline({
        jobDescription: jdText,
        candidates: candidatesPayload,
        files,
        questionCount: parsedCount,
        tone,
      });
      setPipelineResult(data);
    } catch (err) {
      setError(err);
    } finally {
      setLoading(false);
    }
  };

  const result = session.pipelineResult;
  const rankedList = result?.ranking_result?.ranked_candidates || [];
  const activeScore = rankedList.find((c) => c.candidate_id === selectedCandidateId) || rankedList[0];
  const activeId = activeScore?.candidate_id || "";

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-bold text-white flex items-center gap-2">
          <Workflow className="h-5 w-5 text-violet-400" />
          LangGraph End-to-End Recruitment Pipeline
        </h2>
        <p className="text-sm text-slate-400 mt-1">
          Orchestrates Agents 01 → 06 sequentially in a stateful LangGraph workflow via{" "}
          <code className="text-violet-300">POST /api/run-pipeline</code>.
        </p>
      </div>

      <div className="rounded-2xl border border-slate-800 bg-slate-900/60 p-5 space-y-5">
        <JDField value={jdText} onChange={setJdText} rows={5} />

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div>
            <label className="block text-sm font-semibold text-slate-200 mb-1.5">
              Interview Questions per Advancing Candidate (1–20)
            </label>
            <input
              type="number"
              min={1}
              max={20}
              value={questionCount}
              onChange={(e) => setQuestionCount(e.target.value)}
              className="w-full rounded-xl border border-slate-700 bg-slate-950/80 px-3.5 py-2 text-sm text-slate-100 focus:border-violet-500 focus:outline-none"
            />
          </div>
          <div>
            <label className="block text-sm font-semibold text-slate-200 mb-1.5">
              Communication Tone
            </label>
            <select
              value={tone}
              onChange={(e) => setTone(e.target.value)}
              className="w-full rounded-xl border border-slate-700 bg-slate-950/80 px-3.5 py-2 text-sm text-slate-100 focus:border-violet-500 focus:outline-none"
            >
              <option value="professional">Professional</option>
              <option value="warm">Warm</option>
              <option value="concise">Concise</option>
            </select>
          </div>
        </div>

        <div className="rounded-xl border border-dashed border-slate-700 bg-slate-950/60 p-4 space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex flex-wrap items-center gap-2">
              <button
                type="button"
                disabled={cards.length + files.length >= MAX_CANDIDATES_PER_BATCH}
                onClick={() => fileInputRef.current?.click()}
                className="inline-flex items-center gap-2 px-3 py-1.5 rounded-lg bg-violet-600/20 hover:bg-violet-600/30 border border-violet-500/30 text-xs font-semibold text-violet-200 disabled:opacity-40 transition"
              >
                <FileUp className="h-4 w-4 text-violet-400" />
                <span>{files.length > 0 ? "+ Add Another Resume File" : "Upload Resume Files (.pdf, .docx, .txt)"}</span>
              </button>
              <input
                ref={fileInputRef}
                type="file"
                accept=".pdf,.docx,.txt"
                multiple
                onChange={handleFilesSelect}
                className="hidden"
              />
            </div>
            <span className="text-xs text-slate-500">
              {files.length} file{files.length === 1 ? "" : "s"} attached
            </span>
          </div>
          {files.length > 0 && (
            <div className="flex flex-wrap gap-2">
              {files.map((f, idx) => (
                <span
                  key={`${f.name}-${idx}`}
                  className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg bg-slate-800 border border-slate-700 text-xs text-slate-200"
                >
                  {f.name}
                  <button
                    type="button"
                    onClick={() => setFiles((prev) => prev.filter((_, i) => i !== idx))}
                    className="text-slate-400 hover:text-rose-300"
                  >
                    <X className="h-3 w-3" />
                  </button>
                </span>
              ))}
            </div>
          )}
        </div>

        <div className="space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="text-sm font-semibold text-slate-200">
              Candidate Text / JSON Entries ({cards.length})
            </span>
            <div className="flex flex-wrap gap-2">
              {session.candidates.length > 0 && (
                <button
                  type="button"
                  onClick={importSessionCandidates}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 border border-slate-700 text-xs font-semibold text-violet-300"
                >
                  <Users className="h-3.5 w-3.5" />
                  Import Session Candidates ({session.candidates.length})
                </button>
              )}
              <button
                type="button"
                disabled={cards.length + files.length >= MAX_CANDIDATES_PER_BATCH}
                onClick={() => setCards((prev) => [...prev, createCandidateRow(prev.length + 1)])}
                className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 border border-slate-700 text-xs font-semibold text-slate-200 disabled:opacity-40"
              >
                <Plus className="h-3.5 w-3.5" />
                Add Candidate
              </button>
            </div>
          </div>

          <div className="space-y-3">
            {cards.map((card, idx) => (
              <div
                key={card.uid}
                className="rounded-xl border border-slate-800 bg-slate-950/70 p-4 space-y-2.5"
              >
                <div className="flex items-center justify-between gap-3">
                  <input
                    type="text"
                    value={card.candidate_id}
                    onChange={(e) =>
                      setCards((prev) =>
                        prev.map((c, i) =>
                          i === idx ? { ...c, candidate_id: e.target.value } : c
                        )
                      )
                    }
                    placeholder={`Candidate ${idx + 1}`}
                    className="flex-1 rounded-lg border border-slate-700 bg-slate-900 px-3 py-1.5 text-sm text-white focus:border-violet-500 focus:outline-none"
                  />
                  {cards.length > 1 && (
                    <button
                      type="button"
                      onClick={() => setCards((prev) => prev.filter((_, i) => i !== idx))}
                      className="p-1.5 rounded-lg text-slate-400 hover:text-rose-400 hover:bg-slate-800"
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  )}
                </div>
                <textarea
                  rows={3}
                  value={card.resume}
                  onChange={(e) =>
                    setCards((prev) =>
                      prev.map((c, i) => (i === idx ? { ...c, resume: e.target.value } : c))
                    )
                  }
                  placeholder="Paste candidate resume text or ParsedResume JSON..."
                  className="w-full rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-xs text-slate-100 placeholder-slate-500 focus:border-violet-500 focus:outline-none"
                />
              </div>
            ))}
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <button
            type="button"
            disabled={loading}
            onClick={handleRun}
            className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-violet-600 hover:bg-violet-500 disabled:opacity-50 text-sm font-semibold text-white transition"
          >
            {loading && <Loader2 className="h-4 w-4 animate-spin" />}
            {loading ? "Running LangGraph Pipeline..." : "Run Complete LangGraph Pipeline"}
          </button>
          {loading && (
            <span className="text-xs text-slate-400">
              Executing sequential agent nodes — multi-candidate runs may take 15–60s...
            </span>
          )}
        </div>
      </div>

      <ErrorAlert error={error} onRetry={handleRun} />

      {result && (
        <div className="space-y-5">
          {/* Execution Stepper */}
          <div className="rounded-xl border border-slate-800 bg-slate-900/80 p-4">
            <div className="text-xs font-bold uppercase tracking-wider text-violet-300 mb-3">
              LangGraph Execution Path
            </div>
            <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-2">
              {GRAPH_NODES.map((node) => {
                const ran = result.executed_steps?.includes(node.id);
                const skipped = !ran && node.id === "generate_interviews";
                return (
                  <div
                    key={node.id}
                    className={`rounded-lg border px-3 py-2 text-xs font-semibold flex items-center gap-2 ${
                      ran
                        ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-200"
                        : skipped
                        ? "border-amber-500/30 bg-amber-500/10 text-amber-200"
                        : "border-slate-700 bg-slate-800 text-slate-400"
                    }`}
                  >
                    {ran ? (
                      <CheckCircle2 className="h-3.5 w-3.5 text-emerald-400 shrink-0" />
                    ) : (
                      <SkipForward className="h-3.5 w-3.5 text-amber-400 shrink-0" />
                    )}
                    <span className="truncate">
                      {node.label}
                      {skipped ? " (Skipped)" : ""}
                    </span>
                  </div>
                );
              })}
            </div>
          </div>

          {/* Role & Comparison Summary */}
          <div className="rounded-xl border border-slate-800 bg-slate-900/80 p-4 space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <div className="text-xs text-slate-400 uppercase font-semibold">
                  Top Candidate for {result.job_analysis?.job_title || "Role"}
                </div>
                <div className="text-lg font-bold text-white mt-0.5">
                  {result.ranking_result?.top_candidate || "N/A"}
                </div>
                {result.ranking_result?.comparison_summary && (
                  <p className="text-sm text-slate-300 mt-1">
                    {result.ranking_result.comparison_summary}
                  </p>
                )}
              </div>
              <button
                type="button"
                onClick={() => setShowJdSummary((v) => !v)}
                className="px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 border border-slate-700 text-xs font-semibold text-sky-300"
              >
                {showJdSummary ? "Hide Analyzed JD" : "Inspect Analyzed JD"}
              </button>
            </div>
            {showJdSummary && <JobAnalysisView data={result.job_analysis} />}
          </div>

          {/* Master-Detail Candidate Workspace */}
          {rankedList.length > 0 && (
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
              {/* Ranked Candidate Selector */}
              <div className="lg:col-span-4 space-y-2.5">
                <div className="text-xs font-bold uppercase tracking-wider text-slate-400">
                  Ranked Candidates ({rankedList.length})
                </div>
                {rankedList.map((cand) => {
                  const scr = result.screening_results?.[cand.candidate_id];
                  const isSelected = cand.candidate_id === activeId;
                  return (
                    <button
                      key={cand.candidate_id}
                      type="button"
                      onClick={() => setSelectedCandidateId(cand.candidate_id)}
                      className={`w-full text-left rounded-xl border p-3.5 transition ${
                        isSelected
                          ? "border-violet-500/60 bg-violet-600/15"
                          : "border-slate-800 bg-slate-900/70 hover:bg-slate-800/70"
                      }`}
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-bold text-sm text-white truncate">
                          #{cand.rank} {cand.candidate_id}
                        </span>
                        <span className="text-sm font-extrabold text-sky-300">
                          {cand.overall_score}/100
                        </span>
                      </div>
                      <div className="mt-2 flex flex-wrap gap-1.5">
                        {scr?.decision && (
                          <Badge variant={scr.decision}>
                            {scr.decision.replace("_", " ")}
                          </Badge>
                        )}
                        <Badge variant={cand.recommendation}>
                          {cand.recommendation?.replace("_", " ")}
                        </Badge>
                      </div>
                    </button>
                  );
                })}
              </div>

              {/* Detail Workspace */}
              <div className="lg:col-span-8 rounded-2xl border border-slate-800 bg-slate-900/70 p-4 space-y-4">
                <div className="flex flex-wrap gap-1.5 border-b border-slate-800 pb-3">
                  {[
                    { id: "score", label: "Score & Rank" },
                    { id: "screen", label: "Screening" },
                    { id: "profile", label: "Parsed Profile" },
                    { id: "interview", label: "Interview Plan" },
                    { id: "email", label: "Drafted Email" },
                  ].map((tab) => (
                    <button
                      key={tab.id}
                      type="button"
                      onClick={() => setDetailTab(tab.id)}
                      className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition ${
                        detailTab === tab.id
                          ? "bg-violet-600 text-white"
                          : "bg-slate-800 text-slate-300 hover:bg-slate-700"
                      }`}
                    >
                      {tab.label}
                    </button>
                  ))}
                </div>

                {detailTab === "score" && activeScore && (
                  <div className="space-y-4">
                    <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                      {[
                        { label: "Overall", val: activeScore.overall_score },
                        { label: "Skills", val: activeScore.skills_score },
                        { label: "Experience", val: activeScore.experience_score },
                        { label: "Education", val: activeScore.education_score },
                      ].map((m) => (
                        <div
                          key={m.label}
                          className="rounded-xl border border-slate-800 bg-slate-950/60 p-3"
                        >
                          <div className="text-[11px] text-slate-400 uppercase font-semibold">
                            {m.label}
                          </div>
                          <div className="text-xl font-extrabold text-white mt-0.5">
                            {m.val}
                            <span className="text-xs text-slate-500 font-normal">/100</span>
                          </div>
                        </div>
                      ))}
                    </div>
                    {activeScore.rationale && (
                      <p className="text-sm text-slate-200">{activeScore.rationale}</p>
                    )}
                    <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
                      <div className="rounded-xl border border-slate-800 bg-slate-950/60 p-3">
                        <div className="font-bold text-emerald-300 uppercase mb-1.5">
                          Key Highlights
                        </div>
                        <ul className="space-y-1 text-slate-300 list-disc pl-4">
                          {activeScore.key_highlights?.length ? (
                            activeScore.key_highlights.map((h, i) => <li key={i}>{h}</li>)
                          ) : (
                            <li className="text-slate-500">None listed</li>
                          )}
                        </ul>
                      </div>
                      <div className="rounded-xl border border-slate-800 bg-slate-950/60 p-3">
                        <div className="font-bold text-rose-300 uppercase mb-1.5">Deductions</div>
                        <ul className="space-y-1 text-slate-300 list-disc pl-4">
                          {activeScore.deductions?.length ? (
                            activeScore.deductions.map((d, i) => <li key={i}>{d}</li>)
                          ) : (
                            <li className="text-slate-500">None listed</li>
                          )}
                        </ul>
                      </div>
                    </div>
                  </div>
                )}

                {detailTab === "screen" && (
                  <ScreeningResultView data={result.screening_results?.[activeId]} />
                )}

                {detailTab === "profile" && (
                  <ParsedResumeView data={result.parsed_resumes?.[activeId]} />
                )}

                {detailTab === "interview" &&
                  (result.interview_plans?.[activeId] ? (
                    <InterviewPlanView data={result.interview_plans[activeId]} />
                  ) : (
                    <div className="rounded-xl border border-amber-500/30 bg-amber-950/20 p-4 text-sm text-amber-200">
                      Interview question generation was skipped for{" "}
                      <strong>{activeId}</strong> because their screening decision was{" "}
                      <strong>rejected</strong>.
                    </div>
                  ))}

                {detailTab === "email" && (
                  <RecruitmentEmailView data={result.communications?.[activeId]} />
                )}
              </div>
            </div>
          )}

          <JsonDrawer data={result} title="Raw PipelineResult JSON" />
        </div>
      )}
    </div>
  );
}
