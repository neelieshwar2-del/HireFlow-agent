import React, { useState } from "react";
import { ArrowRight, Briefcase, Loader2 } from "lucide-react";
import { analyzeJob, ApiError } from "../api/client";
import { JobAnalysisView } from "../components/AgentResultViews";
import ErrorAlert from "../components/ErrorAlert";
import JsonDrawer from "../components/JsonDrawer";
import { useSession } from "../context/SessionContext";

export default function JDAnalyzerPage() {
  const { session, setJobResult, navigateWithPrefill } = useSession();
  const [text, setText] = useState(session.jobDescriptionRaw || "");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  const handleAnalyze = async () => {
    if (!text.trim()) {
      setError(new ApiError("Please enter a job description before analyzing.", 400));
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const data = await analyzeJob(text);
      setJobResult(text, data);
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
          <Briefcase className="h-5 w-5 text-sky-400" />
          Agent 01: Job Description Analyzer
        </h2>
        <p className="text-sm text-slate-400 mt-1">
          Extracts structured role title, experience, mandatory vs. preferred skills, responsibilities, and requirements via{" "}
          <code className="text-sky-300">POST /api/analyze-job</code>.
        </p>
      </div>

      <div className="rounded-2xl border border-slate-800 bg-slate-900/60 p-5 space-y-4">
        <label className="block text-sm font-semibold text-slate-200">
          Job Description Text
        </label>
        <textarea
          rows={8}
          value={text}
          onChange={(e) => setText(e.target.value)}
          placeholder="Paste the complete job description here..."
          className="w-full rounded-xl border border-slate-700 bg-slate-950/80 px-3.5 py-2.5 text-sm text-slate-100 placeholder-slate-500 focus:border-sky-500 focus:outline-none focus:ring-1 focus:ring-sky-500"
        />

        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <button
              type="button"
              disabled={loading}
              onClick={handleAnalyze}
              className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-sky-600 hover:bg-sky-500 disabled:opacity-50 text-sm font-semibold text-white transition"
            >
              {loading && <Loader2 className="h-4 w-4 animate-spin" />}
              {loading ? "Analyzing JD..." : "Analyze Job Description"}
            </button>
            <button
              type="button"
              disabled={loading}
              onClick={() => {
                setText("");
                setError(null);
              }}
              className="px-3.5 py-2.5 rounded-xl bg-slate-800 hover:bg-slate-700 text-sm font-medium text-slate-300 transition"
            >
              Clear
            </button>
          </div>

          {session.jobAnalysis && (
            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                onClick={() => navigateWithPrefill("screen", { useActiveJD: true })}
                className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 border border-slate-700 text-xs font-semibold text-sky-300"
              >
                Use in Screener <ArrowRight className="h-3 w-3" />
              </button>
              <button
                type="button"
                onClick={() => navigateWithPrefill("rank", { useActiveJD: true })}
                className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 border border-slate-700 text-xs font-semibold text-sky-300"
              >
                Use in Ranker <ArrowRight className="h-3 w-3" />
              </button>
              <button
                type="button"
                onClick={() => navigateWithPrefill("pipeline", { useActiveJD: true })}
                className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-violet-500/15 hover:bg-violet-500/25 border border-violet-500/30 text-xs font-semibold text-violet-300"
              >
                Use in Pipeline <ArrowRight className="h-3 w-3" />
              </button>
            </div>
          )}
        </div>
      </div>

      <ErrorAlert error={error} onRetry={handleAnalyze} />

      {session.jobAnalysis && (
        <div className="space-y-4">
          <JobAnalysisView data={session.jobAnalysis} />
          <JsonDrawer data={session.jobAnalysis} />
        </div>
      )}
    </div>
  );
}
