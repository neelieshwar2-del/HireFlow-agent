import React from "react";
import { AlertTriangle, RefreshCw } from "lucide-react";

export default function ErrorAlert({ error, onRetry }) {
  if (!error) return null;

  const status = error.status;
  let hint = "";
  if (status === 503) {
    hint = "Verify that GEMINI_API_KEY is configured in your backend .env file and restart Flask.";
  } else if (status === 502) {
    hint = "Upstream Gemini API experienced a temporary error or malformed response. You can retry.";
  } else if (status === 415) {
    hint = "Unexpected request Content-Type sent to backend.";
  }

  return (
    <div className="rounded-xl border border-rose-500/40 bg-rose-950/40 p-4 text-rose-200">
      <div className="flex items-start justify-between gap-3">
        <div className="flex items-start gap-3">
          <AlertTriangle className="h-5 w-5 text-rose-400 shrink-0 mt-0.5" />
          <div>
            <div className="font-semibold text-sm flex items-center gap-2">
              <span>{status ? `Error (HTTP ${status})` : "Request Error"}</span>
            </div>
            <p className="text-sm text-rose-100/90 mt-1">{error.message}</p>
            {hint && <p className="text-xs text-rose-300/80 mt-1">{hint}</p>}
          </div>
        </div>
        {error.retryable && onRetry && (
          <button
            type="button"
            onClick={onRetry}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-rose-500/20 hover:bg-rose-500/30 border border-rose-400/30 text-xs font-semibold text-rose-100 shrink-0 transition"
          >
            <RefreshCw className="h-3.5 w-3.5" />
            Retry
          </button>
        )}
      </div>
    </div>
  );
}
