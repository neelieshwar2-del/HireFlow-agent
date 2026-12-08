import React, { useEffect, useState } from "react";
import { Loader2, Mail } from "lucide-react";
import { ApiError, draftCommunication } from "../api/client";
import { RecruitmentEmailView } from "../components/AgentResultViews";
import CandidateResumeField from "../components/CandidateResumeField";
import ErrorAlert from "../components/ErrorAlert";
import JDField from "../components/JDField";
import JsonDrawer from "../components/JsonDrawer";
import { useSession } from "../context/SessionContext";

const MESSAGE_TYPES = [
  { value: "interview_invitation", label: "Interview Invitation" },
  { value: "follow_up", label: "Follow Up" },
  { value: "screening_update", label: "Screening Update" },
  { value: "offer", label: "Offer" },
  { value: "rejection", label: "Rejection" },
];

const TONES = [
  { value: "professional", label: "Professional" },
  { value: "warm", label: "Warm" },
  { value: "concise", label: "Concise" },
];

export default function CommunicationPage() {
  const { session, draftPrefill, setRecruitmentEmail } = useSession();
  const [messageType, setMessageType] = useState("interview_invitation");
  const [tone, setTone] = useState("professional");
  const [jdText, setJdText] = useState(
    session.jobAnalysis
      ? JSON.stringify(session.jobAnalysis, null, 2)
      : session.jobDescriptionRaw || ""
  );
  const [candidateText, setCandidateText] = useState("");
  const [assessmentText, setAssessmentText] = useState("");
  const [customNotes, setCustomNotes] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  useEffect(() => {
    const prefill = draftPrefill.comm;
    if (!prefill) return;
    if (prefill.jdText) setJdText(prefill.jdText);
    if (prefill.candidateText) setCandidateText(prefill.candidateText);
    if (prefill.assessmentJson) setAssessmentText(prefill.assessmentJson);
    if (prefill.suggestedType) setMessageType(prefill.suggestedType);
  }, [draftPrefill.comm]);

  const handleDraft = async () => {
    if (!jdText.trim()) {
      setError(new ApiError("Please provide a job description.", 400));
      return;
    }
    if (!candidateText.trim()) {
      setError(new ApiError("Please provide candidate details or resume text/JSON.", 400));
      return;
    }

    setLoading(true);
    setError(null);
    try {
      const data = await draftCommunication({
        messageType,
        jobDescription: jdText,
        candidate: candidateText,
        assessment: assessmentText,
        tone,
        customNotes,
      });
      setRecruitmentEmail(data);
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
          <Mail className="h-5 w-5 text-sky-400" />
          Agent 06: Recruitment Communication
        </h2>
        <p className="text-sm text-slate-400 mt-1">
          Drafts structured candidate emails (draft-only; copy to send) via{" "}
          <code className="text-sky-300">POST /api/draft-communication</code>.
        </p>
      </div>

      <div className="rounded-2xl border border-slate-800 bg-slate-900/60 p-5 space-y-4">
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div>
            <label className="block text-sm font-semibold text-slate-200 mb-1.5">
              Message Type
            </label>
            <select
              value={messageType}
              onChange={(e) => setMessageType(e.target.value)}
              className="w-full rounded-xl border border-slate-700 bg-slate-950/80 px-3.5 py-2.5 text-sm text-slate-100 focus:border-sky-500 focus:outline-none"
            >
              {MESSAGE_TYPES.map((t) => (
                <option key={t.value} value={t.value}>
                  {t.label}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-sm font-semibold text-slate-200 mb-1.5">
              Tone
            </label>
            <select
              value={tone}
              onChange={(e) => setTone(e.target.value)}
              className="w-full rounded-xl border border-slate-700 bg-slate-950/80 px-3.5 py-2.5 text-sm text-slate-100 focus:border-sky-500 focus:outline-none"
            >
              {TONES.map((t) => (
                <option key={t.value} value={t.value}>
                  {t.label}
                </option>
              ))}
            </select>
          </div>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
          <JDField value={jdText} onChange={setJdText} rows={6} />
          <CandidateResumeField
            label="Candidate Details / Resume (text or ParsedResume JSON)"
            textValue={candidateText}
            onTextChange={(val, cand) => {
              setCandidateText(val);
              if (cand?.screeningResult) {
                setAssessmentText(JSON.stringify(cand.screeningResult, null, 2));
              }
            }}
            allowFile={false}
            rows={6}
          />
        </div>

        <div>
          <div className="flex items-center justify-between mb-1.5">
            <label className="text-sm font-semibold text-slate-200">
              Assessment Context (optional — ScreeningResult or CandidateScore JSON)
            </label>
            {assessmentText && (
              <button
                type="button"
                onClick={() => setAssessmentText("")}
                className="text-xs text-slate-400 hover:text-rose-300"
              >
                Clear Assessment
              </button>
            )}
          </div>
          <textarea
            rows={3}
            value={assessmentText}
            onChange={(e) => setAssessmentText(e.target.value)}
            placeholder="Optional: paste ScreeningResult or RankingResult JSON..."
            className="w-full rounded-xl border border-slate-700 bg-slate-950/80 px-3.5 py-2 text-xs text-slate-100 placeholder-slate-500 focus:border-sky-500 focus:outline-none"
          />
        </div>

        <div>
          <label className="block text-sm font-semibold text-slate-200 mb-1.5">
            Recruiter Custom Notes (optional)
          </label>
          <input
            type="text"
            value={customNotes}
            onChange={(e) => setCustomNotes(e.target.value)}
            placeholder="e.g., Technical round on Tuesday at 11:00 AM IST via Google Meet"
            className="w-full rounded-xl border border-slate-700 bg-slate-950/80 px-3.5 py-2.5 text-sm text-slate-100 placeholder-slate-500 focus:border-sky-500 focus:outline-none"
          />
        </div>

        <button
          type="button"
          disabled={loading}
          onClick={handleDraft}
          className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-sky-600 hover:bg-sky-500 disabled:opacity-50 text-sm font-semibold text-white transition"
        >
          {loading && <Loader2 className="h-4 w-4 animate-spin" />}
          {loading ? "Drafting Email..." : "Draft Email"}
        </button>
      </div>

      <ErrorAlert error={error} onRetry={handleDraft} />

      {session.recruitmentEmail && (
        <div className="space-y-4">
          <RecruitmentEmailView data={session.recruitmentEmail} />
          <JsonDrawer data={session.recruitmentEmail} />
        </div>
      )}
    </div>
  );
}
