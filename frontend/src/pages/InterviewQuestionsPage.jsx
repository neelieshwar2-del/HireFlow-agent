import React, { useEffect, useState } from "react";
import { Check, Copy, HelpCircle, Loader2 } from "lucide-react";
import { ApiError, generateQuestions } from "../api/client";
import { InterviewPlanView } from "../components/AgentResultViews";
import CandidateResumeField from "../components/CandidateResumeField";
import ErrorAlert from "../components/ErrorAlert";
import JDField from "../components/JDField";
import JsonDrawer from "../components/JsonDrawer";
import { useSession } from "../context/SessionContext";

export default function InterviewQuestionsPage() {
  const { session, draftPrefill, setInterviewPlan } = useSession();
  const [jdText, setJdText] = useState(
    session.jobAnalysis
      ? JSON.stringify(session.jobAnalysis, null, 2)
      : session.jobDescriptionRaw || ""
  );
  const [resumeText, setResumeText] = useState("");
  const [file, setFile] = useState(null);
  const [screeningText, setScreeningText] = useState("");
  const [questionCount, setQuestionCount] = useState(8);
  const [focusAreas, setFocusAreas] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [copiedAll, setCopiedAll] = useState(false);

  useEffect(() => {
    const prefill = draftPrefill.interview;
    if (!prefill) return;
    if (prefill.jdText) setJdText(prefill.jdText);
    if (prefill.resumeText) {
      setFile(null);
      setResumeText(prefill.resumeText);
    }
    if (prefill.screeningJson) setScreeningText(prefill.screeningJson);
  }, [draftPrefill.interview]);

  const handleGenerate = async () => {
    if (!jdText.trim()) {
      setError(new ApiError("Please provide a job description.", 400));
      return;
    }
    const parsedCount = Number(questionCount);
    if (!Number.isInteger(parsedCount) || parsedCount < 1 || parsedCount > 20) {
      setError(new ApiError("question_count must be an integer between 1 and 20.", 400));
      return;
    }

    setLoading(true);
    setError(null);
    try {
      const data = await generateQuestions({
        jobDescription: jdText,
        resume: resumeText,
        file,
        screening: file ? "" : screeningText,
        focusAreas,
        questionCount: parsedCount,
      });
      setInterviewPlan(data);
    } catch (err) {
      setError(err);
    } finally {
      setLoading(false);
    }
  };

  const plan = session.interviewPlan;

  const copyAllQuestions = async () => {
    if (!plan?.questions?.length) return;
    const text = plan.questions
      .map(
        (q, i) =>
          `Q${i + 1} [${q.category} | ${q.difficulty}] (${q.skill_targeted || "General"})\n${q.question}${
            q.expected_good_answer ? `\nExpected: ${q.expected_good_answer}` : ""
          }${q.follow_up_question ? `\nFollow-up: ${q.follow_up_question}` : ""}`
      )
      .join("\n\n");
    try {
      await navigator.clipboard.writeText(text);
      setCopiedAll(true);
      setTimeout(() => setCopiedAll(false), 1800);
    } catch {
      // Ignore
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-bold text-white flex items-center gap-2">
          <HelpCircle className="h-5 w-5 text-sky-400" />
          Agent 05: Interview Question Generator
        </h2>
        <p className="text-sm text-slate-400 mt-1">
          Generates 1–20 tailored interview questions, expected answers, follow-ups, and rubrics via{" "}
          <code className="text-sky-300">POST /api/generate-questions</code>.
        </p>
      </div>

      <div className="rounded-2xl border border-slate-800 bg-slate-900/60 p-5 space-y-4">
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
          <JDField value={jdText} onChange={setJdText} rows={6} />
          <CandidateResumeField
            label="Candidate Resume (optional)"
            textValue={resumeText}
            onTextChange={(val, cand) => {
              setResumeText(val);
              if (cand?.screeningResult) {
                setScreeningText(JSON.stringify(cand.screeningResult, null, 2));
              }
            }}
            file={file}
            onFileChange={setFile}
            onFileError={(msg) => setError(msg ? new ApiError(msg, 400) : null)}
            allowEmpty
            rows={4}
          />
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div>
            <label className="block text-sm font-semibold text-slate-200 mb-1.5">
              Question Count (1–20)
            </label>
            <input
              type="number"
              min={1}
              max={20}
              value={questionCount}
              onChange={(e) => setQuestionCount(e.target.value)}
              className="w-full rounded-xl border border-slate-700 bg-slate-950/80 px-3.5 py-2 text-sm text-slate-100 focus:border-sky-500 focus:outline-none"
            />
          </div>
          <div>
            <label className="block text-sm font-semibold text-slate-200 mb-1.5">
              Focus Areas (optional)
            </label>
            <input
              type="text"
              value={focusAreas}
              onChange={(e) => setFocusAreas(e.target.value)}
              placeholder="e.g., Flask APIs, MongoDB indexing, system design"
              className="w-full rounded-xl border border-slate-700 bg-slate-950/80 px-3.5 py-2 text-sm text-slate-100 placeholder-slate-500 focus:border-sky-500 focus:outline-none"
            />
          </div>
        </div>

        <div>
          <div className="flex items-center justify-between mb-1.5">
            <label className="text-sm font-semibold text-slate-200">
              Screening Context (optional — JSON/text mode only)
            </label>
            {screeningText && (
              <button
                type="button"
                onClick={() => setScreeningText("")}
                className="text-xs text-slate-400 hover:text-rose-300"
              >
                Clear Screening
              </button>
            )}
          </div>
          <textarea
            rows={3}
            disabled={Boolean(file)}
            value={screeningText}
            onChange={(e) => setScreeningText(e.target.value)}
            placeholder={
              file
                ? "Disabled while a resume file is attached (multipart upload ignores screening)."
                : "Optional: paste ScreeningResult JSON from Agent 03 to probe candidate gaps..."
            }
            className="w-full rounded-xl border border-slate-700 bg-slate-950/80 px-3.5 py-2 text-xs text-slate-100 placeholder-slate-500 focus:border-sky-500 focus:outline-none disabled:opacity-50"
          />
        </div>

        <div className="flex flex-wrap items-center justify-between gap-3">
          <button
            type="button"
            disabled={loading}
            onClick={handleGenerate}
            className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-sky-600 hover:bg-sky-500 disabled:opacity-50 text-sm font-semibold text-white transition"
          >
            {loading && <Loader2 className="h-4 w-4 animate-spin" />}
            {loading ? "Generating Questions..." : "Generate Interview Questions"}
          </button>

          {plan && (
            <button
              type="button"
              onClick={copyAllQuestions}
              className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl bg-slate-800 hover:bg-slate-700 border border-slate-700 text-xs font-semibold text-slate-200"
            >
              {copiedAll ? (
                <Check className="h-3.5 w-3.5 text-emerald-400" />
              ) : (
                <Copy className="h-3.5 w-3.5" />
              )}
              {copiedAll ? "Copied Questions" : "Copy All Questions as Text"}
            </button>
          )}
        </div>
      </div>

      <ErrorAlert error={error} onRetry={handleGenerate} />

      {plan && (
        <div className="space-y-4">
          <InterviewPlanView data={plan} />
          <JsonDrawer data={plan} />
        </div>
      )}
    </div>
  );
}
