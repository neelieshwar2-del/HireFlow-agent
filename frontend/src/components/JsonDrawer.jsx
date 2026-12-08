import React, { useState } from "react";
import { Check, ChevronDown, ChevronRight, Code2, Copy } from "lucide-react";

export default function JsonDrawer({ data, title = "Raw JSON Output" }) {
  const [open, setOpen] = useState(false);
  const [copied, setCopied] = useState(false);

  if (!data) return null;

  const formatted = JSON.stringify(data, null, 2);

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(formatted);
      setCopied(true);
      setTimeout(() => setCopied(false), 1800);
    } catch {
      // Ignore clipboard errors
    }
  };

  return (
    <div className="rounded-xl border border-slate-800 bg-slate-900/70 overflow-hidden">
      <div className="flex items-center justify-between px-4 py-2.5 bg-slate-900">
        <button
          type="button"
          onClick={() => setOpen((v) => !v)}
          className="flex items-center gap-2 text-xs font-semibold text-slate-300 hover:text-white transition"
        >
          {open ? <ChevronDown className="h-4 w-4" /> : <ChevronRight className="h-4 w-4" />}
          <Code2 className="h-4 w-4 text-sky-400" />
          <span>{title}</span>
        </button>
        <button
          type="button"
          onClick={handleCopy}
          className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md bg-slate-800 hover:bg-slate-700 text-xs text-slate-300 transition"
        >
          {copied ? <Check className="h-3.5 w-3.5 text-emerald-400" /> : <Copy className="h-3.5 w-3.5" />}
          <span>{copied ? "Copied" : "Copy JSON"}</span>
        </button>
      </div>
      {open && (
        <pre className="p-4 text-xs text-slate-200 overflow-x-auto border-t border-slate-800 bg-slate-950/70 max-h-96">
          {formatted}
        </pre>
      )}
    </div>
  );
}
