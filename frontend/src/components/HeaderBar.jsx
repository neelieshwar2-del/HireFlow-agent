import React, { useEffect, useState } from "react";
import { Activity, Briefcase, LogOut, RefreshCw, Trash2, User, Users } from "lucide-react";
import { checkHealth } from "../api/client";
import { useAuth } from "../context/AuthContext";
import { useSession } from "../context/SessionContext";

export default function HeaderBar() {
  const { user, logout } = useAuth();
  const { session, clearSession, setActiveTab } = useSession();
  const [health, setHealth] = useState({ state: "checking", label: "Checking backend..." });

  const refreshHealth = async () => {
    setHealth({ state: "checking", label: "Checking..." });
    try {
      const res = await checkHealth();
      setHealth({
        state: "ok",
        label: `${res.service || "HireFlow AI"} (${res.status || "healthy"})`,
      });
    } catch {
      setHealth({ state: "down", label: "Backend Unreachable" });
    }
  };

  useEffect(() => {
    refreshHealth();
  }, []);

  const hasSessionData =
    Boolean(session.jobAnalysis) ||
    Boolean(session.jobDescriptionRaw) ||
    session.candidates.length > 0 ||
    Boolean(session.rankingResult) ||
    Boolean(session.interviewPlan) ||
    Boolean(session.recruitmentEmail) ||
    Boolean(session.pipelineResult);

  return (
    <header className="border-b border-slate-800 bg-slate-900/80 backdrop-blur px-6 py-3.5 flex flex-wrap items-center justify-between gap-3">
      <div className="flex flex-wrap items-center gap-3">
        <button
          type="button"
          onClick={refreshHealth}
          title="Click to re-check GET /api/health"
          className={`inline-flex items-center gap-2 px-3 py-1 rounded-full text-xs font-semibold border transition ${
            health.state === "ok"
              ? "bg-emerald-500/10 text-emerald-300 border-emerald-500/30 hover:bg-emerald-500/20"
              : health.state === "down"
              ? "bg-rose-500/10 text-rose-300 border-rose-500/30 hover:bg-rose-500/20"
              : "bg-slate-800 text-slate-300 border-slate-700"
          }`}
        >
          <span
            className={`h-2 w-2 rounded-full ${
              health.state === "ok"
                ? "bg-emerald-400"
                : health.state === "down"
                ? "bg-rose-400"
                : "bg-slate-400 animate-pulse"
            }`}
          />
          <Activity className="h-3.5 w-3.5" />
          <span>{health.label}</span>
          <RefreshCw className="h-3 w-3 opacity-70" />
        </button>

        <div className="hidden sm:flex items-center gap-2 text-xs text-slate-400">
          <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md bg-slate-800/80 border border-slate-700/70">
            <Briefcase className="h-3.5 w-3.5 text-sky-400" />
            <span>
              Active JD:{" "}
              <strong className="text-slate-200">
                {session.jobAnalysis?.job_title || (session.jobDescriptionRaw ? "Raw Text" : "None")}
              </strong>
            </span>
          </span>
          <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md bg-slate-800/80 border border-slate-700/70">
            <Users className="h-3.5 w-3.5 text-violet-400" />
            <span>
              Session Candidates:{" "}
              <strong className="text-slate-200">{session.candidates.length}</strong>
            </span>
          </span>
        </div>
      </div>

      <div className="flex items-center gap-2">
        {hasSessionData && (
          <button
            type="button"
            onClick={clearSession}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 border border-slate-700 text-xs font-medium text-slate-300 transition"
          >
            <Trash2 className="h-3.5 w-3.5 text-rose-400" />
            Clear Session
          </button>
        )}
        <button
          type="button"
          onClick={() => setActiveTab("profile")}
          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 border border-slate-700 text-xs font-semibold text-slate-200 transition"
        >
          <User className="h-3.5 w-3.5 text-sky-400" />
          <span>{user?.full_name || user?.email || "Profile"}</span>
        </button>
        <button
          type="button"
          onClick={async () => {
            clearSession();
            await logout();
          }}
          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-rose-500/15 hover:bg-rose-500/25 border border-rose-500/30 text-xs font-semibold text-rose-200 transition"
        >
          <LogOut className="h-3.5 w-3.5" />
          Sign out
        </button>
      </div>
    </header>
  );
}
