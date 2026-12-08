import React, { createContext, useContext, useEffect, useState } from "react";

const STORAGE_KEY = "hireflow_session_workspace_v1";

const EMPTY_SESSION = {
  jobDescriptionRaw: "",
  jobAnalysis: null,
  candidates: [], // [{ id, name, rawText, parsedResume, screeningResult }]
  rankingResult: null,
  interviewPlan: null,
  recruitmentEmail: null,
  pipelineResult: null,
};

const SessionContext = createContext(null);

export function SessionProvider({ children }) {
  const [session, setSession] = useState(() => {
    try {
      const saved = sessionStorage.getItem(STORAGE_KEY);
      if (saved) {
        return { ...EMPTY_SESSION, ...JSON.parse(saved) };
      }
    } catch {
      // Ignore storage errors
    }
    return EMPTY_SESSION;
  });

  const [activeTab, setActiveTab] = useState("jd");
  const [draftPrefill, setDraftPrefill] = useState({});

  useEffect(() => {
    try {
      sessionStorage.setItem(STORAGE_KEY, JSON.stringify(session));
    } catch {
      // Ignore storage quota errors
    }
  }, [session]);

  const setJobResult = (rawText, analysis) => {
    setSession((prev) => ({
      ...prev,
      jobDescriptionRaw: rawText ?? prev.jobDescriptionRaw,
      jobAnalysis: analysis,
    }));
  };

  const upsertCandidate = ({ id, name, rawText, parsedResume, screeningResult }) => {
    setSession((prev) => {
      const candidateName =
        name?.trim() ||
        parsedResume?.full_name?.trim() ||
        `Candidate ${prev.candidates.length + 1}`;
      const existingIdx = prev.candidates.findIndex(
        (c) => (id && c.id === id) || c.name.toLowerCase() === candidateName.toLowerCase()
      );
      const next = [...prev.candidates];
      if (existingIdx >= 0) {
        next[existingIdx] = {
          ...next[existingIdx],
          name: candidateName,
          rawText: rawText ?? next[existingIdx].rawText,
          parsedResume: parsedResume ?? next[existingIdx].parsedResume,
          screeningResult: screeningResult ?? next[existingIdx].screeningResult,
        };
      } else {
        next.push({
          id: id || `cand_${Date.now()}_${Math.random().toString(36).slice(2, 7)}`,
          name: candidateName,
          rawText: rawText || "",
          parsedResume: parsedResume || null,
          screeningResult: screeningResult || null,
        });
      }
      return { ...prev, candidates: next };
    });
  };

  const setRankingResult = (rankingResult) => {
    setSession((prev) => ({ ...prev, rankingResult }));
  };

  const setInterviewPlan = (interviewPlan) => {
    setSession((prev) => ({ ...prev, interviewPlan }));
  };

  const setRecruitmentEmail = (recruitmentEmail) => {
    setSession((prev) => ({ ...prev, recruitmentEmail }));
  };

  const setPipelineResult = (pipelineResult) => {
    setSession((prev) => ({ ...prev, pipelineResult }));
  };

  const clearSession = () => {
    setSession(EMPTY_SESSION);
    setDraftPrefill({});
    try {
      sessionStorage.removeItem(STORAGE_KEY);
    } catch {
      // Ignore
    }
  };

  const navigateWithPrefill = (tab, prefill = {}) => {
    setDraftPrefill((prev) => ({ ...prev, [tab]: { ...prefill, _ts: Date.now() } }));
    setActiveTab(tab);
  };

  return (
    <SessionContext.Provider
      value={{
        session,
        activeTab,
        setActiveTab,
        draftPrefill,
        navigateWithPrefill,
        setJobResult,
        upsertCandidate,
        setRankingResult,
        setInterviewPlan,
        setRecruitmentEmail,
        setPipelineResult,
        clearSession,
      }}
    >
      {children}
    </SessionContext.Provider>
  );
}

export function useSession() {
  const ctx = useContext(SessionContext);
  if (!ctx) {
    throw new Error("useSession must be used inside SessionProvider");
  }
  return ctx;
}
