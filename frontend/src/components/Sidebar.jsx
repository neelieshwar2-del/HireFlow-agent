import React from "react";
import {
  Award,
  Briefcase,
  CheckCircle2,
  ChevronRight,
  FileText,
  HelpCircle,
  History,
  Mail,
  Workflow,
} from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { useSession } from "../context/SessionContext";

export const NAV_ITEMS = [
  { id: "jd", step: "01", label: "JD Analyzer", endpoint: "/api/analyze-job", icon: Briefcase },
  { id: "resume", step: "02", label: "Resume Parser", endpoint: "/api/parse-resume", icon: FileText },
  { id: "screen", step: "03", label: "Candidate Screener", endpoint: "/api/screen-candidate", icon: CheckCircle2 },
  { id: "rank", step: "04", label: "Scorer & Ranker", endpoint: "/api/rank-candidates", icon: Award },
  { id: "interview", step: "05", label: "Interview Questions", endpoint: "/api/generate-questions", icon: HelpCircle },
  { id: "comm", step: "06", label: "Communication", endpoint: "/api/draft-communication", icon: Mail },
  { id: "pipeline", step: "LG", label: "LangGraph Pipeline", endpoint: "/api/run-pipeline", icon: Workflow, accent: true },
  { id: "history", step: "DB", label: "My History", endpoint: "/api/history", icon: History },
];

function getInitials(name, email) {
  const source = (name || email || "U").trim();
  const parts = source.split(/\s+/).filter(Boolean);
  if (parts.length >= 2) {
    return (parts[0][0] + parts[1][0]).toUpperCase();
  }
  return source.slice(0, 2).toUpperCase();
}

export default function Sidebar() {
  const { user } = useAuth();
  const { activeTab, setActiveTab } = useSession();
  const displayName = user?.full_name || user?.email || "User";
  const displayRole = user?.role_title || "Recruiter";
  const initials = getInitials(user?.full_name, user?.email);
  const isProfileActive = activeTab === "profile";

  return (
    <aside className="w-full lg:w-72 shrink-0 border-b lg:border-b-0 lg:border-r border-slate-800 bg-slate-900/95 flex flex-col">
      <div className="px-5 py-5 border-b border-slate-800">
        <div className="flex items-center gap-2.5">
          <div className="h-9 w-9 rounded-xl bg-gradient-to-br from-sky-500 to-violet-600 flex items-center justify-center font-bold text-white shadow-lg shadow-sky-500/20">
            HF
          </div>
          <div>
            <h1 className="text-lg font-bold tracking-tight text-white">HireFlow AI</h1>
            <p className="text-xs text-slate-400">Recruitment Automation</p>
          </div>
        </div>
      </div>

      <nav className="p-3 flex lg:flex-col gap-1.5 overflow-x-auto lg:flex-1">
        {NAV_ITEMS.map((item) => {
          const Icon = item.icon;
          const isActive = activeTab === item.id;
          return (
            <button
              key={item.id}
              type="button"
              onClick={() => setActiveTab(item.id)}
              className={`flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-left transition shrink-0 lg:w-full border ${
                isActive
                  ? item.accent
                    ? "bg-violet-600/20 border-violet-500/50 text-white"
                    : "bg-sky-600/20 border-sky-500/50 text-white"
                  : "bg-transparent border-transparent text-slate-400 hover:bg-slate-800/70 hover:text-slate-200"
              }`}
            >
              <span
                className={`inline-flex items-center justify-center h-6 w-6 rounded-md text-[11px] font-bold shrink-0 ${
                  isActive
                    ? item.accent
                      ? "bg-violet-500 text-white"
                      : "bg-sky-500 text-white"
                    : "bg-slate-800 text-slate-400"
                }`}
              >
                {item.step}
              </span>
              <div className="min-w-0 flex-1">
                <div className="text-sm font-semibold truncate flex items-center gap-1.5">
                  <Icon className="h-3.5 w-3.5 shrink-0 opacity-80" />
                  <span>{item.label}</span>
                </div>
                <div className="text-[11px] text-slate-500 truncate hidden lg:block">
                  {item.endpoint}
                </div>
              </div>
            </button>
          );
        })}
      </nav>

      <div className="hidden lg:block mt-auto p-3 border-t border-slate-800">
        <button
          type="button"
          onClick={() => setActiveTab("profile")}
          className={`w-full flex items-center gap-3 px-3 py-2.5 rounded-xl text-left transition border ${
            isProfileActive
              ? "bg-sky-600/20 border-sky-500/50"
              : "bg-slate-800/40 border-slate-800 hover:bg-slate-800/80"
          }`}
        >
          <span className="h-9 w-9 rounded-full bg-gradient-to-br from-sky-500 to-blue-600 flex items-center justify-center text-xs font-bold text-white shrink-0 shadow">
            {initials}
          </span>
          <div className="min-w-0 flex-1">
            <div className="text-sm font-semibold text-white truncate">{displayName}</div>
            <div className="text-xs text-slate-400 truncate">{displayRole}</div>
          </div>
          <ChevronRight className="h-4 w-4 text-slate-500 shrink-0" />
        </button>
      </div>
    </aside>
  );
}
