import React from "react";
import { FileUp, X } from "lucide-react";
import { validateResumeFile } from "../api/client";
import { useSession } from "../context/SessionContext";

export default function CandidateResumeField({
  label = "Candidate Resume",
  textValue,
  onTextChange,
  file,
  onFileChange,
  onFileError,
  allowFile = true,
  allowEmpty = false,
  rows = 6,
}) {
  const { session } = useSession();

  const handleFileSelect = (e) => {
    const selected = e.target.files?.[0] || null;
    if (!selected) {
      onFileChange?.(null);
      return;
    }
    const err = validateResumeFile(selected);
    if (err) {
      onFileError?.(err);
      e.target.value = "";
      return;
    }
    onFileError?.(null);
    onFileChange?.(selected);
  };

  const handleLoadCandidate = (candId) => {
    const cand = session.candidates.find((c) => c.id === candId);
    if (!cand) return;
    onFileChange?.(null);
    if (cand.parsedResume) {
      onTextChange(JSON.stringify(cand.parsedResume, null, 2), cand);
    } else {
      onTextChange(cand.rawText || "", cand);
    }
  };

  return (
    <div className="space-y-2">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <label className="text-sm font-semibold text-slate-200">{label}</label>
        {session.candidates.length > 0 && (
          <select
            defaultValue=""
            onChange={(e) => {
              if (e.target.value) handleLoadCandidate(e.target.value);
              e.target.value = "";
            }}
            className="rounded-lg border border-slate-700 bg-slate-800 px-2.5 py-1 text-xs text-slate-200 focus:border-sky-500 focus:outline-none"
          >
            <option value="">Load from Session Pool ({session.candidates.length})...</option>
            {session.candidates.map((c) => (
              <option key={c.id} value={c.id}>
                {c.name} {c.parsedResume ? "(Parsed)" : "(Raw)"}
              </option>
            ))}
          </select>
        )}
      </div>

      {allowFile && (
        <div className="rounded-xl border border-dashed border-slate-700 bg-slate-900/70 px-3.5 py-2.5 flex flex-wrap items-center justify-between gap-2">
          <label className="inline-flex items-center gap-2 text-xs text-slate-300 cursor-pointer">
            <FileUp className="h-4 w-4 text-sky-400" />
            <span>{file ? file.name : "Upload .pdf, .docx, or .txt (max 10 MB)"}</span>
            <input
              type="file"
              accept=".pdf,.docx,.txt"
              onChange={handleFileSelect}
              className="hidden"
            />
          </label>
          {file && (
            <button
              type="button"
              onClick={() => onFileChange?.(null)}
              className="inline-flex items-center gap-1 px-2 py-1 rounded-md bg-slate-800 hover:bg-slate-700 text-xs text-slate-300"
            >
              <X className="h-3 w-3" />
              Clear File
            </button>
          )}
        </div>
      )}

      <textarea
        rows={rows}
        disabled={Boolean(file)}
        value={textValue}
        onChange={(e) => onTextChange(e.target.value, null)}
        placeholder={
          file
            ? `File '${file.name}' selected — clear file to type or paste text instead.`
            : allowEmpty
            ? "Optional: paste resume text or ParsedResume JSON..."
            : "Paste candidate resume text or ParsedResume JSON..."
        }
        className="w-full rounded-xl border border-slate-700 bg-slate-950/80 px-3.5 py-2.5 text-sm text-slate-100 placeholder-slate-500 focus:border-sky-500 focus:outline-none focus:ring-1 focus:ring-sky-500 disabled:opacity-50"
      />
    </div>
  );
}
