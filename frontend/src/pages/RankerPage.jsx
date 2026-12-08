import React, { useEffect, useRef, useState } from "react";
import {
  ArrowRight,
  Award,
  ChevronDown,
  ChevronRight,
  FileUp,
  Loader2,
  Plus,
  Trash2,
  Users,
  X,
} from "lucide-react";
import {
  ApiError,
  MAX_CANDIDATES_PER_BATCH,
  rankCandidates,
  tryParseJsonObject,
  validateResumeFile,
} from "../api/client";
import Badge from "../components/Badge";
import ErrorAlert from "../components/ErrorAlert";
import JDField from "../components/JDField";
import JsonDrawer from "../components/JsonDrawer";
import { useSession } from "../context/SessionContext";

function createBlankCard(idx) {
  return {
    uid: `card_${Date.now()}_${Math.random().toString(36).slice(2, 7)}`,
    candidate_id: `Candidate ${idx}`,
    resume: "",
    screening: "",
  };
}

export default function RankerPage() {
  const { session, draftPrefill, setRankingResult, navigateWithPrefill } = useSession();
  const [jdText, setJdText] = useState(
    session.jobAnalysis
      ? JSON.stringify(session.jobAnalysis, null, 2)
      : session.jobDescriptionRaw || ""
  );
  const [cards, setCards] = useState([createBlankCard(1)]);
  const [files, setFiles] = useState([]);
  const fileInputRef = useRef(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [expandedRows, setExpandedRows] = useState({});

  const importSessionCandidates = () => {
    if (!session.candidates.length) return;
    const imported = session.candidates.slice(0, MAX_CANDIDATES_PER_BATCH).map((c) => ({
      uid: c.id,
      candidate_id: c.name,
      resume: c.parsedResume ? JSON.stringify(c.parsedResume, null, 2) : c.rawText || "",
      screening: c.screeningResult ? JSON.stringify(c.screeningResult, null, 2) : "",
    }));
    setCards(imported);
  };

  useEffect(() => {
    const prefill = draftPrefill.rank;
    if (!prefill) return;
    if (prefill.useActiveJD && session.jobAnalysis) {
      setJdText(JSON.stringify(session.jobAnalysis, null, 2));
    }
    if (prefill.importSession) {
      importSessionCandidates();
    }
  }, [draftPrefill.rank]);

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

  const handleRank = async () => {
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
          `A maximum of ${MAX_CANDIDATES_PER_BATCH} candidates can be ranked per request.`,
          400
        )
      );
      return;
    }

    const candidatesPayload = filledCards.map((c, idx) => {
      const entry = {
        candidate_id: c.candidate_id.trim() || `Candidate ${idx + 1}`,
        resume: tryParseJsonObject(c.resume),
      };
      if (c.screening.trim()) {
        entry.screening = tryParseJsonObject(c.screening);
      }
      return entry;
    });

    setLoading(true);
    setError(null);
    try {
      const data = await rankCandidates({
        jobDescription: jdText,
        candidates: candidatesPayload,
        files,
      });
      setRankingResult(data);
    } catch (err) {
      setError(err);
    } finally {
      setLoading(false);
    }
  };

  const ranking = session.rankingResult;

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-bold text-white flex items-center gap-2">
          <Award className="h-5 w-5 text-sky-400" />
          Agent 04: Candidate Scorer &amp; Ranker
        </h2>
        <p className="text-sm text-slate-400 mt-1">
          Scores up to 20 candidates (0–100) across skills, experience, and education via{" "}
          <code className="text-sky-300">POST /api/rank-candidates</code>.
        </p>
      </div>

      <div className="rounded-2xl border border-slate-800 bg-slate-900/60 p-5 space-y-5">
        <JDField value={jdText} onChange={setJdText} rows={5} />

        <div className="rounded-xl border border-dashed border-slate-700 bg-slate-950/60 p-4 space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex flex-wrap items-center gap-2">
              <button
                type="button"
                disabled={cards.length + files.length >= MAX_CANDIDATES_PER_BATCH}
                onClick={() => fileInputRef.current?.click()}
                className="inline-flex items-center gap-2 px-3 py-1.5 rounded-lg bg-sky-600/20 hover:bg-sky-600/30 border border-sky-500/30 text-xs font-semibold text-sky-200 disabled:opacity-40 transition"
              >
                <FileUp className="h-4 w-4 text-sky-400" />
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
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 border border-slate-700 text-xs font-semibold text-sky-300"
                >
                  <Users className="h-3.5 w-3.5" />
                  Import Session Candidates ({session.candidates.length})
                </button>
              )}
              <button
                type="button"
                disabled={cards.length + files.length >= MAX_CANDIDATES_PER_BATCH}
                onClick={() => setCards((prev) => [...prev, createBlankCard(prev.length + 1)])}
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
                className="rounded-xl border border-slate-800 bg-slate-950/70 p-4 space-y-3"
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
                    className="flex-1 rounded-lg border border-slate-700 bg-slate-900 px-3 py-1.5 text-sm text-white focus:border-sky-500 focus:outline-none"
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
                  rows={4}
                  value={card.resume}
                  onChange={(e) =>
                    setCards((prev) =>
                      prev.map((c, i) => (i === idx ? { ...c, resume: e.target.value } : c))
                    )
                  }
                  placeholder="Paste candidate resume text or ParsedResume JSON..."
                  className="w-full rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-xs text-slate-100 placeholder-slate-500 focus:border-sky-500 focus:outline-none"
                />

                {files.length === 0 && (
                  <input
                    type="text"
                    value={card.screening}
                    onChange={(e) =>
                      setCards((prev) =>
                        prev.map((c, i) =>
                          i === idx ? { ...c, screening: e.target.value } : c
                        )
                      )
                    }
                    placeholder="Optional: ScreeningResult JSON (available in JSON mode)"
                    className="w-full rounded-lg border border-slate-800 bg-slate-900/70 px-3 py-1.5 text-xs text-slate-300 placeholder-slate-500 focus:border-sky-500 focus:outline-none"
                  />
                )}
              </div>
            ))}
          </div>
        </div>

        <button
          type="button"
          disabled={loading}
          onClick={handleRank}
          className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-sky-600 hover:bg-sky-500 disabled:opacity-50 text-sm font-semibold text-white transition"
        >
          {loading && <Loader2 className="h-4 w-4 animate-spin" />}
          {loading ? "Scoring & Ranking..." : "Score & Rank Candidates"}
        </button>
      </div>

      <ErrorAlert error={error} onRetry={handleRank} />

      {ranking && (
        <div className="space-y-4">
          <div className="rounded-xl border border-emerald-500/30 bg-emerald-950/20 p-4 flex flex-wrap items-center justify-between gap-3">
            <div>
              <div className="text-xs uppercase tracking-wider font-semibold text-emerald-300">
                Top Ranked Candidate
              </div>
              <div className="text-lg font-bold text-white mt-0.5">
                {ranking.top_candidate || "N/A"}
              </div>
              {ranking.comparison_summary && (
                <p className="text-sm text-slate-300 mt-1">{ranking.comparison_summary}</p>
              )}
            </div>
          </div>

          <div className="space-y-3">
            {ranking.ranked_candidates?.map((cand) => {
              const isOpen = Boolean(expandedRows[cand.rank]);
              return (
                <div
                  key={`${cand.rank}-${cand.candidate_id}`}
                  className="rounded-xl border border-slate-800 bg-slate-900/80 p-4"
                >
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <div className="flex items-center gap-3">
                      <span className="h-8 w-8 rounded-lg bg-slate-800 border border-slate-700 flex items-center justify-center text-sm font-bold text-sky-400">
                        #{cand.rank}
                      </span>
                      <div>
                        <div className="font-bold text-white text-sm">{cand.candidate_id}</div>
                        <div className="text-xs text-slate-400 mt-0.5">
                          Skills: {cand.skills_score} • Experience: {cand.experience_score} • Education: {cand.education_score}
                        </div>
                      </div>
                    </div>

                    <div className="flex items-center gap-3">
                      <div className="text-right">
                        <div className="text-lg font-extrabold text-white">
                          {cand.overall_score}
                          <span className="text-xs text-slate-400 font-normal">/100</span>
                        </div>
                      </div>
                      <Badge variant={cand.recommendation}>
                        {cand.recommendation?.replace("_", " ")}
                      </Badge>
                      <button
                        type="button"
                        onClick={() =>
                          setExpandedRows((prev) => ({
                            ...prev,
                            [cand.rank]: !prev[cand.rank],
                          }))
                        }
                        className="p-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-300"
                      >
                        {isOpen ? (
                          <ChevronDown className="h-4 w-4" />
                        ) : (
                          <ChevronRight className="h-4 w-4" />
                        )}
                      </button>
                    </div>
                  </div>

                  <div className="mt-3 h-2 w-full rounded-full bg-slate-800 overflow-hidden">
                    <div
                      className="h-full rounded-full bg-gradient-to-r from-sky-500 to-emerald-400"
                      style={{ width: `${Math.min(100, Math.max(0, cand.overall_score))}%` }}
                    />
                  </div>

                  {isOpen && (
                    <div className="mt-4 pt-3 border-t border-slate-800 space-y-3 text-sm">
                      {cand.rationale && <p className="text-slate-200">{cand.rationale}</p>}
                      <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
                        <div>
                          <span className="font-bold text-emerald-300 uppercase">Key Highlights</span>
                          <ul className="mt-1 space-y-1 text-slate-300 list-disc pl-4">
                            {cand.key_highlights?.length ? (
                              cand.key_highlights.map((h, i) => <li key={i}>{h}</li>)
                            ) : (
                              <li className="text-slate-500">None listed</li>
                            )}
                          </ul>
                        </div>
                        <div>
                          <span className="font-bold text-rose-300 uppercase">Deductions</span>
                          <ul className="mt-1 space-y-1 text-slate-300 list-disc pl-4">
                            {cand.deductions?.length ? (
                              cand.deductions.map((d, i) => <li key={i}>{d}</li>)
                            ) : (
                              <li className="text-slate-500">None listed</li>
                            )}
                          </ul>
                        </div>
                      </div>
                      <div className="flex flex-wrap gap-2 pt-1">
                        <button
                          type="button"
                          onClick={() => {
                            const matched = cards.find(
                              (c) => c.candidate_id === cand.candidate_id
                            );
                            navigateWithPrefill("comm", {
                              jdText,
                              candidateText: matched?.resume || cand.candidate_id,
                              assessmentJson: JSON.stringify(cand, null, 2),
                              suggestedType:
                                cand.recommendation === "strong_hire"
                                  ? "interview_invitation"
                                  : cand.recommendation === "weak_fit"
                                  ? "rejection"
                                  : "follow_up",
                            });
                          }}
                          className="inline-flex items-center gap-1 px-2.5 py-1 rounded-md bg-slate-800 hover:bg-slate-700 text-xs font-semibold text-sky-300"
                        >
                          Draft Communication <ArrowRight className="h-3 w-3" />
                        </button>
                      </div>
                    </div>
                  )}
                </div>
              );
            })}
          </div>

          <JsonDrawer data={ranking} />
        </div>
      )}
    </div>
  );
}
