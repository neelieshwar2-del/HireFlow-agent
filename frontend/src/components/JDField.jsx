import React from "react";
import { Sparkles } from "lucide-react";
import { useSession } from "../context/SessionContext";

export default function JDField({
  value,
  onChange,
  label = "Job Description (raw text or JobAnalysis JSON)",
  rows = 6,
}) {
  const { session } = useSession();

  const canLoadStructured = Boolean(session.jobAnalysis);
  const canLoadRaw = Boolean(session.jobDescriptionRaw?.trim());

  return (
    <div className="space-y-2">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <label className="text-sm font-semibold text-slate-200">{label}</label>
        <div className="flex items-center gap-2">
          {canLoadStructured && (
            <button
              type="button"
              onClick={() => onChange(JSON.stringify(session.jobAnalysis, null, 2))}
              className="inline-flex items-center gap-1 px-2.5 py-1 rounded-md bg-sky-500/15 hover:bg-sky-500/25 border border-sky-500/30 text-xs font-medium text-sky-300 transition"
            >
              <Sparkles className="h-3 w-3" />
              Use Active JobAnalysis
            </button>
          )}
          {canLoadRaw && (
            <button
              type="button"
              onClick={() => onChange(session.jobDescriptionRaw)}
              className="inline-flex items-center gap-1 px-2.5 py-1 rounded-md bg-slate-800 hover:bg-slate-700 border border-slate-700 text-xs font-medium text-slate-300 transition"
            >
              Use Raw JD Text
            </button>
          )}
        </div>
      </div>
      <textarea
        rows={rows}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        placeholder="Paste job description text or structured JobAnalysis JSON..."
        className="w-full rounded-xl border border-slate-700 bg-slate-950/80 px-3.5 py-2.5 text-sm text-slate-100 placeholder-slate-500 focus:border-sky-500 focus:outline-none focus:ring-1 focus:ring-sky-500"
      />
    </div>
  );
}
