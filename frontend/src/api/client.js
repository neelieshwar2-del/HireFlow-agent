/**
 * API client strictly mapped to existing HireFlow AI Flask endpoints.
 */

export const MAX_FILE_SIZE_BYTES = 10 * 1024 * 1024; // 10 MB (matches document_parser.py)
export const MAX_CANDIDATES_PER_BATCH = 20; // matches candidate_ranker.py & pipeline.py
export const ALLOWED_FILE_EXTENSIONS = [".pdf", ".docx", ".txt"];

const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || "").replace(/\/+$/, "");
const RENDER_DIRECT_URL = "https://hireflow-agent-kn44.onrender.com";

export class ApiError extends Error {
  constructor(message, status, retryable = false) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.retryable = retryable;
  }
}

export function validateResumeFile(file) {
  if (!file) return "Please select a file.";
  const dotIdx = file.name.lastIndexOf(".");
  const ext = dotIdx >= 0 ? file.name.slice(dotIdx).toLowerCase() : "";
  if (!ALLOWED_FILE_EXTENSIONS.includes(ext)) {
    return `Unsupported file format '${ext || "none"}'. Supported: .pdf, .docx, .txt.`;
  }
  if (file.size === 0) {
    return "Selected file is empty.";
  }
  if (file.size > MAX_FILE_SIZE_BYTES) {
    return "Selected file exceeds the 10 MB size limit.";
  }
  return null;
}

export function tryParseJsonObject(raw) {
  if (typeof raw !== "string") return raw;
  const trimmed = raw.trim();
  if (!trimmed.startsWith("{")) return raw;
  try {
    const parsed = JSON.parse(trimmed);
    if (parsed && typeof parsed === "object" && !Array.isArray(parsed)) {
      return parsed;
    }
    return raw;
  } catch {
    return raw;
  }
}

let authTokenGetter = () => null;
let unauthorizedHandler = null;

export function configureApiAuth(getToken, onUnauthorized) {
  authTokenGetter = getToken;
  unauthorizedHandler = onUnauthorized;
}

async function requestApi(url, options = {}) {
  const isVercelProd =
    typeof window !== "undefined" && window.location.hostname.endsWith("vercel.app");
  const base =
    API_BASE_URL || (isVercelProd && url === "/api/run-pipeline" ? RENDER_DIRECT_URL : "");
  const fullUrl = url.startsWith("http") ? url : `${base}${url}`;
  const token = authTokenGetter?.();
  const headers = { ...(options.headers || {}) };
  if (token && !headers.Authorization) {
    headers.Authorization = `Bearer ${token}`;
  }

  let response;
  try {
    response = await fetch(fullUrl, { ...options, headers });
  } catch (err) {
    throw new ApiError(
      "Unable to reach the HireFlow Flask backend on /api. Ensure the Flask server is running.",
      0,
      true
    );
  }

  let body = null;
  try {
    body = await response.json();
  } catch {
    throw new ApiError(`Server returned non-JSON response (HTTP ${response.status}).`, response.status, response.status >= 500);
  }

  if (response.status === 401 && !url.startsWith("/api/auth/login") && !url.startsWith("/api/auth/register")) {
    unauthorizedHandler?.();
  }

  if (!response.ok || !body?.success) {
    const msg = body?.error || `Request failed with HTTP ${response.status}.`;
    const retryable = response.status === 502 || response.status === 503;
    throw new ApiError(msg, response.status, retryable);
  }

  return body;
}

export async function checkHealth() {
  return requestApi("/api/health", { method: "GET" });
}

export async function registerUser({ fullName, email, password, confirmPassword, termsAccepted }) {
  const res = await requestApi("/api/auth/register", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      full_name: fullName,
      email,
      password,
      confirm_password: confirmPassword,
      terms_accepted: termsAccepted,
    }),
  });
  return res.data;
}

export async function loginUser({ email, password }) {
  const res = await requestApi("/api/auth/login", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password }),
  });
  return res.data;
}

export async function refreshAuthSession(refreshToken) {
  const res = await requestApi("/api/auth/refresh", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ refresh_token: refreshToken }),
  });
  return res.data;
}

export async function logoutUser() {
  const res = await requestApi("/api/auth/logout", { method: "POST" });
  return res.data;
}

export async function forgotPassword(email) {
  const res = await requestApi("/api/auth/forgot-password", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email }),
  });
  return res.data;
}

export async function resetPassword({ accessToken, newPassword, confirmPassword }) {
  const res = await requestApi("/api/auth/reset-password", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      access_token: accessToken,
      new_password: newPassword,
      confirm_password: confirmPassword,
    }),
  });
  return res.data;
}

export async function getProfile() {
  const res = await requestApi("/api/auth/me", { method: "GET" });
  return res.data;
}

export async function updateProfile({ fullName, company, roleTitle }) {
  const res = await requestApi("/api/auth/me", {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      full_name: fullName,
      company,
      role_title: roleTitle,
    }),
  });
  return res.data;
}

export async function changePassword({ currentPassword, newPassword, confirmPassword }) {
  const res = await requestApi("/api/auth/change-password", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      current_password: currentPassword,
      new_password: newPassword,
      confirm_password: confirmPassword,
    }),
  });
  return res.data;
}

export async function getHistory() {
  const res = await requestApi("/api/history", { method: "GET" });
  return res.data;
}

export async function deleteHistoryItem(recordId) {
  const res = await requestApi(`/api/history/${recordId}`, { method: "DELETE" });
  return res.data;
}

export async function analyzeJob(jobDescription) {
  const res = await requestApi("/api/analyze-job", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ job_description: jobDescription }),
  });
  return res.data;
}

export async function parseResumeText(resumeText) {
  const res = await requestApi("/api/parse-resume", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ resume_text: resumeText }),
  });
  return res.data;
}

export async function parseResumeFile(file) {
  const fd = new FormData();
  fd.append("file", file);
  const res = await requestApi("/api/parse-resume", {
    method: "POST",
    body: fd,
  });
  return res.data;
}

export async function screenCandidate({ jobDescription, resume, file }) {
  if (file) {
    const fd = new FormData();
    fd.append(
      "job_description",
      typeof jobDescription === "string" ? jobDescription : JSON.stringify(jobDescription)
    );
    fd.append("file", file);
    const res = await requestApi("/api/screen-candidate", { method: "POST", body: fd });
    return res.data;
  }

  const res = await requestApi("/api/screen-candidate", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      job_description: tryParseJsonObject(jobDescription),
      resume: tryParseJsonObject(resume),
    }),
  });
  return res.data;
}

export async function rankCandidates({ jobDescription, candidates, files }) {
  if (files && files.length > 0) {
    const fd = new FormData();
    fd.append(
      "job_description",
      typeof jobDescription === "string" ? jobDescription : JSON.stringify(jobDescription)
    );
    for (const file of files) {
      fd.append("files", file);
    }
    if (candidates && candidates.length > 0) {
      fd.append("candidates", JSON.stringify(candidates));
    }
    const res = await requestApi("/api/rank-candidates", { method: "POST", body: fd });
    return res.data;
  }

  const res = await requestApi("/api/rank-candidates", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      job_description: tryParseJsonObject(jobDescription),
      candidates,
    }),
  });
  return res.data;
}

export async function generateQuestions({
  jobDescription,
  resume,
  file,
  screening,
  focusAreas,
  questionCount,
}) {
  if (file) {
    const fd = new FormData();
    fd.append(
      "job_description",
      typeof jobDescription === "string" ? jobDescription : JSON.stringify(jobDescription)
    );
    fd.append("file", file);
    if (questionCount != null) fd.append("question_count", String(questionCount));
    if (focusAreas && focusAreas.trim()) fd.append("focus_areas", focusAreas.trim());
    const res = await requestApi("/api/generate-questions", { method: "POST", body: fd });
    return res.data;
  }

  const payload = {
    job_description: tryParseJsonObject(jobDescription),
    question_count: questionCount,
  };
  if (resume && (typeof resume !== "string" || resume.trim())) {
    payload.resume = tryParseJsonObject(resume);
  }
  if (screening && (typeof screening !== "string" || screening.trim())) {
    payload.screening = tryParseJsonObject(screening);
  }
  if (focusAreas && focusAreas.trim()) {
    payload.focus_areas = focusAreas.trim();
  }

  const res = await requestApi("/api/generate-questions", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return res.data;
}

export async function draftCommunication({
  messageType,
  jobDescription,
  candidate,
  assessment,
  tone,
  customNotes,
}) {
  const payload = {
    message_type: messageType,
    job_description: tryParseJsonObject(jobDescription),
    candidate: tryParseJsonObject(candidate),
    tone,
  };
  if (assessment && (typeof assessment !== "string" || assessment.trim())) {
    payload.assessment = tryParseJsonObject(assessment);
  }
  if (customNotes && customNotes.trim()) {
    payload.custom_notes = customNotes.trim();
  }

  const res = await requestApi("/api/draft-communication", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return res.data;
}

export async function runPipeline({
  jobDescription,
  candidates,
  files,
  questionCount,
  tone,
}) {
  if (files && files.length > 0) {
    const fd = new FormData();
    fd.append(
      "job_description",
      typeof jobDescription === "string" ? jobDescription : JSON.stringify(jobDescription)
    );
    if (questionCount != null) fd.append("question_count", String(questionCount));
    if (tone) fd.append("tone", tone);
    for (const file of files) {
      fd.append("files", file);
    }
    if (candidates && candidates.length > 0) {
      fd.append("candidates", JSON.stringify(candidates));
    }
    const res = await requestApi("/api/run-pipeline", { method: "POST", body: fd });
    return res.data;
  }

  const res = await requestApi("/api/run-pipeline", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      job_description: tryParseJsonObject(jobDescription),
      candidates,
      question_count: questionCount,
      tone,
    }),
  });
  return res.data;
}
