import React from "react";

const VARIANT_CLASSES = {
  shortlisted: "bg-emerald-500/15 text-emerald-300 border-emerald-500/30",
  strong_hire: "bg-emerald-500/15 text-emerald-300 border-emerald-500/30",
  easy: "bg-emerald-500/15 text-emerald-300 border-emerald-500/30",
  eligible: "bg-emerald-500/15 text-emerald-300 border-emerald-500/30",
  needs_review: "bg-amber-500/15 text-amber-300 border-amber-500/30",
  consider: "bg-amber-500/15 text-amber-300 border-amber-500/30",
  medium: "bg-amber-500/15 text-amber-300 border-amber-500/30",
  rejected: "bg-rose-500/15 text-rose-300 border-rose-500/30",
  weak_fit: "bg-rose-500/15 text-rose-300 border-rose-500/30",
  hard: "bg-rose-500/15 text-rose-300 border-rose-500/30",
  not_eligible: "bg-rose-500/15 text-rose-300 border-rose-500/30",
  info: "bg-sky-500/15 text-sky-300 border-sky-500/30",
  purple: "bg-violet-500/15 text-violet-300 border-violet-500/30",
  neutral: "bg-slate-700/60 text-slate-300 border-slate-600/60",
};

export default function Badge({ variant = "neutral", children, className = "" }) {
  const key = String(variant).toLowerCase();
  const style = VARIANT_CLASSES[key] || VARIANT_CLASSES.neutral;
  return (
    <span
      className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold border uppercase tracking-wide ${style} ${className}`}
    >
      {children}
    </span>
  );
}
