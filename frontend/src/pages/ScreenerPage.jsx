import React, { useEffect, useState } from "react";
import { ArrowRight, CheckCircle2, Loader2 } from "lucide-react";
import { ApiError, screenCandidate } from "../api/client";
import { ScreeningResultView } from "../components/AgentResultViews";
import CandidateResumeField from "../components/CandidateResumeField";
import ErrorAlert from "../components/ErrorAlert";
import JDField from "../components/JDField";
import JsonDrawer from "../components/JsonDrawer";
import { useSession } from "../context/SessionContext";

export default function ScreenerPage() {
  const { session, draftPrefill, upsertCandidate, navigateWithPrefill } = useSession();
  const [jdText, setJdText] = useState(
    session.jobAnalysis
      ? JSON.stringify(session.jobAnalysis, null, 2)
      : session.jobDescriptionRaw || ""
  );
  const [resumeText, setResumeText] = useState("");
  const [file, setFile] = useState(null);
  const [selectedCandidate, setSelectedCandidate] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [result, setResult] = useState(null);

  useEffect(() => {
    const prefill = draftPrefill.screen;
    if (!prefill) return;
    if (prefill.useActiveJD && session.jobAnalysis) {
      setJdText(JSON.stringify(session.jobAnalysis, null, 2));
    }
    if (prefill.resumeJson) {
      setFile(null);
      setResumeText(prefill.resumeJson);
    }
  }, [draftPrefill.screen]);

  const handleScreen = async () => {
    if (!jdText.trim()) {
      setError(new ApiError("Please provide a job description.", 400));
      return;
    }
    if (!file && !resumeText.trim()) {
      setError(new ApiError("Please provide candidate resume text, JSON, or upload a file.", 400));
      return;
    }

    setLoading(true);
    setError(null);
    try {
      const data = await screenCandidate({
        jobDescription: jdText,
        resume: resumeText,
        file,
      });
      setResult(data);

      const candName =
        selectedCandidate?.name ||
        (file ? file.name.replace(/\.[^.]+$/, "") : "Screened Candidate");
      upsertCandidate({
        id: selectedCandidate?.id,
        name: candName,
        rawText: file ? undefined : resumeText,
        screeningResult: data,
      });
    } catch (err) {
      setError(err);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-bold text-white flex items-center gap-2">
          <CheckCircle2 className="h-5 w-5 text-sky-400" />
          Agent 03: Candidate Screener
        </h2>
        <p className="text-sm text-slate-400 mt-1">
          Evaluates candidate eligibility, mandatory &amp; preferred skill coverage, and gaps via{" "}
          <code className="text-sky-300">POST /api/screen-candidate</code>.
        </p>
      </div>

      <div className="rounded-2xl border border-slate-800 bg-slate-900/60 p-5 space-y-4">
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
          <JDField value={jdText} onChange={setJdText} rows={7} />
          <CandidateResumeField
            textValue={resumeText}
            onTextChange={(val, cand) => {
              setResumeText(val);
              setSelectedCandidate(cand);
            }}
            file={file}
            onFileChange={(f) => {
              setFile(f);
              setSelectedCandidate(null);
            }}
            onFileError={(msg) => setError(msg ? new ApiError(msg, 400) : null)}
            rows={5}
          />
        </div>

        <div className="flex flex-wrap items-center justify-between gap-3">
          <button
            type="button"
            disabled={loading}
            onClick={handleScreen}
            className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-sky-600 hover:bg-sky-500 disabled:opacity-50 text-sm font-semibold text-white transition"
          >
            {loading && <Loader2 className="h-4 w-4 animate-spin" />}
            {loading ? "Screening Candidate..." : "Screen Candidate"}
          </button>

          {result && (
            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                onClick={() =>
                  navigateWithPrefill("interview", {
                    jdText,
                    resumeText: file ? "" : resumeText,
                    screeningJson: JSON.stringify(result, null, 2),
                  })
                }
                className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 border border-slate-700 text-xs font-semibold text-sky-300"
              >
                Generate Interview Qs <ArrowRight className="h-3 w-3" />
              </button>
              <button
                type="button"
                onClick={() =>
                  navigateWithPrefill("comm", {
                    jdText,
                    candidateText: file ? "" : resumeText,
                    assessmentJson: JSON.stringify(result, null, 2),
                    suggestedType:
                      result.decision === "shortlisted"
                        ? "interview_invitation"
                        : result.decision === "rejected"
                        ? "rejection"
                        : "follow_up",
                  })
                }
                className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 border border-slate-700 text-xs font-semibold text-sky-300"
              >
                Draft Communication <ArrowRight className="h-3 w-3" />
              </button>
            </div>
          )}
        </div>
      </div>

      <ErrorAlert error={error} onRetry={handleScreen} />

      {result && (
        <div className="space-y-4">
          <ScreeningResultView data={result} />
          <JsonDrawer data={result} />
        </div>
      )}
    </div>
  );
}
