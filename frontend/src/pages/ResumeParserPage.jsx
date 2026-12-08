import React, { useState } from "react";
import { ArrowRight, FileText, FileUp, Loader2, X } from "lucide-react";
import { ApiError, parseResumeFile, parseResumeText, validateResumeFile } from "../api/client";
import { ParsedResumeView } from "../components/AgentResultViews";
import ErrorAlert from "../components/ErrorAlert";
import JsonDrawer from "../components/JsonDrawer";
import { useSession } from "../context/SessionContext";

export default function ResumeParserPage() {
  const { session, upsertCandidate, navigateWithPrefill } = useSession();
  const [mode, setMode] = useState("file"); // "file" | "text"
  const [file, setFile] = useState(null);
  const [text, setText] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [latestParsed, setLatestParsed] = useState(
    session.candidates[session.candidates.length - 1]?.parsedResume || null
  );

  const handleFileChange = (e) => {
    const selected = e.target.files?.[0] || null;
    if (!selected) {
      setFile(null);
      return;
    }
    const validationErr = validateResumeFile(selected);
    if (validationErr) {
      setError(new ApiError(validationErr, 400));
      e.target.value = "";
      return;
    }
    setError(null);
    setFile(selected);
  };

  const handleParse = async () => {
    setError(null);
    if (mode === "file" && !file) {
      setError(new ApiError("Please upload a .pdf, .docx, or .txt resume file.", 400));
      return;
    }
    if (mode === "text" && !text.trim()) {
      setError(new ApiError("Please paste resume text before parsing.", 400));
      return;
    }

    setLoading(true);
    try {
      const data =
        mode === "file" ? await parseResumeFile(file) : await parseResumeText(text);
      setLatestParsed(data);
      const fallbackName = file ? file.name.replace(/\.[^.]+$/, "") : "";
      upsertCandidate({
        name: data.full_name || fallbackName,
        rawText: mode === "text" ? text : "",
        parsedResume: data,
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
          <FileText className="h-5 w-5 text-sky-400" />
          Agent 02: Resume Parser
        </h2>
        <p className="text-sm text-slate-400 mt-1">
          Extracts structured candidate profiles from PDF, DOCX, TXT uploads or plain text via{" "}
          <code className="text-sky-300">POST /api/parse-resume</code>.
        </p>
      </div>

      <div className="rounded-2xl border border-slate-800 bg-slate-900/60 p-5 space-y-4">
        <div className="inline-flex rounded-xl bg-slate-950 p-1 border border-slate-800">
          <button
            type="button"
            onClick={() => setMode("file")}
            className={`px-3.5 py-1.5 rounded-lg text-xs font-semibold transition ${
              mode === "file" ? "bg-sky-600 text-white" : "text-slate-400 hover:text-white"
            }`}
          >
            Upload File (.pdf, .docx, .txt)
          </button>
          <button
            type="button"
            onClick={() => setMode("text")}
            className={`px-3.5 py-1.5 rounded-lg text-xs font-semibold transition ${
              mode === "text" ? "bg-sky-600 text-white" : "text-slate-400 hover:text-white"
            }`}
          >
            Paste Resume Text
          </button>
        </div>

        {mode === "file" ? (
          <div className="rounded-xl border border-dashed border-slate-700 bg-slate-950/60 p-6 flex flex-col items-center justify-center text-center gap-3">
            <FileUp className="h-8 w-8 text-sky-400" />
            <label className="cursor-pointer">
              <span className="px-4 py-2 rounded-lg bg-slate-800 hover:bg-slate-700 border border-slate-700 text-xs font-semibold text-slate-200 transition">
                {file ? `Selected: ${file.name}` : "Choose Resume File"}
              </span>
              <input
                type="file"
                accept=".pdf,.docx,.txt"
                onChange={handleFileChange}
                className="hidden"
              />
            </label>
            <p className="text-xs text-slate-500">
              Supports selectable-text .pdf, .docx, and .txt up to 10 MB.
            </p>
            {file && (
              <button
                type="button"
                onClick={() => setFile(null)}
                className="inline-flex items-center gap-1 text-xs text-rose-300 hover:text-rose-200"
              >
                <X className="h-3.5 w-3.5" /> Remove File
              </button>
            )}
          </div>
        ) : (
          <textarea
            rows={8}
            value={text}
            onChange={(e) => setText(e.target.value)}
            placeholder="Paste candidate resume text here..."
            className="w-full rounded-xl border border-slate-700 bg-slate-950/80 px-3.5 py-2.5 text-sm text-slate-100 placeholder-slate-500 focus:border-sky-500 focus:outline-none focus:ring-1 focus:ring-sky-500"
          />
        )}

        <div className="flex flex-wrap items-center justify-between gap-3">
          <button
            type="button"
            disabled={loading}
            onClick={handleParse}
            className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-sky-600 hover:bg-sky-500 disabled:opacity-50 text-sm font-semibold text-white transition"
          >
            {loading && <Loader2 className="h-4 w-4 animate-spin" />}
            {loading ? "Parsing Resume..." : "Parse Resume"}
          </button>

          {latestParsed && (
            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                onClick={() =>
                  navigateWithPrefill("screen", {
                    resumeJson: JSON.stringify(latestParsed, null, 2),
                  })
                }
                className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 border border-slate-700 text-xs font-semibold text-sky-300"
              >
                Screen Candidate <ArrowRight className="h-3 w-3" />
              </button>
              <button
                type="button"
                onClick={() => navigateWithPrefill("rank", { importSession: true })}
                className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 border border-slate-700 text-xs font-semibold text-sky-300"
              >
                Open Ranker Pool ({session.candidates.length}) <ArrowRight className="h-3 w-3" />
              </button>
            </div>
          )}
        </div>
      </div>

      <ErrorAlert error={error} onRetry={handleParse} />

      {latestParsed && (
        <div className="space-y-4">
          <ParsedResumeView data={latestParsed} />
          <JsonDrawer data={latestParsed} />
        </div>
      )}
    </div>
  );
}
