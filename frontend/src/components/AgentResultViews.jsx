import React, { useState } from "react";
import {
  Briefcase,
  Check,
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  Copy,
  GraduationCap,
  Mail,
  MapPin,
  Phone,
  User,
  XCircle,
} from "lucide-react";
import Badge from "./Badge";

function EmptyValue({ text = "Not specified" }) {
  return <span className="italic text-slate-500">{text}</span>;
}

export function JobAnalysisView({ data }) {
  if (!data) return null;
  const meta = [
    { label: "Job Title", value: data.job_title },
    { label: "Experience", value: data.experience },
    { label: "Employment Type", value: data.employment_type },
    { label: "Location", value: data.location },
    { label: "Education", value: data.education },
  ];

  return (
    <div className="space-y-4">
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
        {meta.map((item) => (
          <div key={item.label} className="rounded-xl border border-slate-800 bg-slate-900/80 p-3.5">
            <div className="text-[11px] uppercase tracking-wider text-slate-400 font-semibold">
              {item.label}
            </div>
            <div className="mt-1 text-sm font-semibold text-white">
              {item.value ? item.value : <EmptyValue />}
            </div>
          </div>
        ))}
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <div className="rounded-xl border border-slate-800 bg-slate-900/80 p-4">
          <h4 className="text-xs font-bold uppercase tracking-wider text-sky-400 mb-2.5">
            Mandatory Skills ({data.mandatory_skills?.length || 0})
          </h4>
          {data.mandatory_skills?.length ? (
            <div className="flex flex-wrap gap-1.5">
              {data.mandatory_skills.map((skill, idx) => (
                <span
                  key={`${skill}-${idx}`}
                  className="px-2.5 py-1 rounded-lg bg-sky-500/15 border border-sky-500/30 text-xs font-medium text-sky-200"
                >
                  {skill}
                </span>
              ))}
            </div>
          ) : (
            <p className="text-xs text-slate-500">None listed.</p>
          )}
        </div>

        <div className="rounded-xl border border-slate-800 bg-slate-900/80 p-4">
          <h4 className="text-xs font-bold uppercase tracking-wider text-slate-400 mb-2.5">
            Preferred Skills ({data.preferred_skills?.length || 0})
          </h4>
          {data.preferred_skills?.length ? (
            <div className="flex flex-wrap gap-1.5">
              {data.preferred_skills.map((skill, idx) => (
                <span
                  key={`${skill}-${idx}`}
                  className="px-2.5 py-1 rounded-lg bg-slate-800 border border-slate-700 text-xs font-medium text-slate-300"
                >
                  {skill}
                </span>
              ))}
            </div>
          ) : (
            <p className="text-xs text-slate-500">None listed.</p>
          )}
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <div className="rounded-xl border border-slate-800 bg-slate-900/80 p-4">
          <h4 className="text-xs font-bold uppercase tracking-wider text-slate-300 mb-2.5">
            Responsibilities
          </h4>
          {data.responsibilities?.length ? (
            <ul className="space-y-1.5 text-sm text-slate-300 list-disc pl-4">
              {data.responsibilities.map((item, idx) => (
                <li key={idx}>{item}</li>
              ))}
            </ul>
          ) : (
            <p className="text-xs text-slate-500">None listed.</p>
          )}
        </div>

        <div className="rounded-xl border border-slate-800 bg-slate-900/80 p-4">
          <h4 className="text-xs font-bold uppercase tracking-wider text-slate-300 mb-2.5">
            Additional Requirements
          </h4>
          {data.additional_requirements?.length ? (
            <ul className="space-y-1.5 text-sm text-slate-300 list-disc pl-4">
              {data.additional_requirements.map((item, idx) => (
                <li key={idx}>{item}</li>
              ))}
            </ul>
          ) : (
            <p className="text-xs text-slate-500">None listed.</p>
          )}
        </div>
      </div>
    </div>
  );
}

export function ParsedResumeView({ data }) {
  if (!data) return null;

  return (
    <div className="space-y-4">
      <div className="rounded-xl border border-slate-800 bg-slate-900/80 p-4 space-y-3">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <div className="flex items-center gap-2 text-lg font-bold text-white">
              <User className="h-5 w-5 text-sky-400" />
              <span>{data.full_name || <EmptyValue text="Unnamed Candidate" />}</span>
            </div>
            <div className="mt-1.5 flex flex-wrap gap-4 text-xs text-slate-300">
              <span className="inline-flex items-center gap-1.5">
                <Mail className="h-3.5 w-3.5 text-slate-400" />
                {data.email || <EmptyValue />}
              </span>
              <span className="inline-flex items-center gap-1.5">
                <Phone className="h-3.5 w-3.5 text-slate-400" />
                {data.phone || <EmptyValue />}
              </span>
              <span className="inline-flex items-center gap-1.5">
                <MapPin className="h-3.5 w-3.5 text-slate-400" />
                {data.location || <EmptyValue />}
              </span>
            </div>
          </div>
          {data.total_experience && (
            <Badge variant="info">{data.total_experience}</Badge>
          )}
        </div>
        {data.summary && <p className="text-sm text-slate-300 leading-relaxed">{data.summary}</p>}
      </div>

      <div className="rounded-xl border border-slate-800 bg-slate-900/80 p-4">
        <h4 className="text-xs font-bold uppercase tracking-wider text-sky-400 mb-2.5">
          Skills ({data.skills?.length || 0})
        </h4>
        {data.skills?.length ? (
          <div className="flex flex-wrap gap-1.5">
            {data.skills.map((skill, idx) => (
              <span
                key={`${skill}-${idx}`}
                className="px-2.5 py-1 rounded-lg bg-sky-500/15 border border-sky-500/30 text-xs font-medium text-sky-200"
              >
                {skill}
              </span>
            ))}
          </div>
        ) : (
          <p className="text-xs text-slate-500">No skills extracted.</p>
        )}
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <div className="rounded-xl border border-slate-800 bg-slate-900/80 p-4">
          <h4 className="text-xs font-bold uppercase tracking-wider text-slate-300 mb-3 flex items-center gap-1.5">
            <Briefcase className="h-3.5 w-3.5 text-sky-400" />
            Work Experience ({data.experience?.length || 0})
          </h4>
          {data.experience?.length ? (
            <div className="space-y-3">
              {data.experience.map((exp, idx) => (
                <div key={idx} className="rounded-lg border border-slate-800 bg-slate-950/60 p-3">
                  <div className="flex flex-wrap items-center justify-between gap-1">
                    <span className="font-semibold text-sm text-white">
                      {exp.job_title || "Role"}
                    </span>
                    {exp.duration && (
                      <span className="text-xs text-slate-400">{exp.duration}</span>
                    )}
                  </div>
                  <div className="text-xs text-sky-300 mt-0.5">{exp.company}</div>
                  {exp.responsibilities?.length > 0 && (
                    <ul className="mt-2 space-y-1 text-xs text-slate-300 list-disc pl-4">
                      {exp.responsibilities.map((r, rIdx) => (
                        <li key={rIdx}>{r}</li>
                      ))}
                    </ul>
                  )}
                </div>
              ))}
            </div>
          ) : (
            <p className="text-xs text-slate-500">No work experience extracted.</p>
          )}
        </div>

        <div className="space-y-4">
          <div className="rounded-xl border border-slate-800 bg-slate-900/80 p-4">
            <h4 className="text-xs font-bold uppercase tracking-wider text-slate-300 mb-3 flex items-center gap-1.5">
              <GraduationCap className="h-3.5 w-3.5 text-violet-400" />
              Education ({data.education?.length || 0})
            </h4>
            {data.education?.length ? (
              <div className="space-y-2">
                {data.education.map((edu, idx) => (
                  <div key={idx} className="rounded-lg border border-slate-800 bg-slate-950/60 p-3">
                    <div className="font-semibold text-sm text-white">{edu.degree || "Degree"}</div>
                    <div className="text-xs text-slate-300 mt-0.5">
                      {edu.institution} {edu.year ? `(${edu.year})` : ""}
                    </div>
                  </div>
                ))}
              </div>
            ) : (
              <p className="text-xs text-slate-500">No education entries extracted.</p>
            )}
          </div>

          <div className="rounded-xl border border-slate-800 bg-slate-900/80 p-4 space-y-3">
            <div>
              <h5 className="text-xs font-bold uppercase tracking-wider text-slate-400">Projects</h5>
              <p className="text-xs text-slate-300 mt-1">
                {data.projects?.length ? data.projects.join(" • ") : <EmptyValue text="None" />}
              </p>
            </div>
            <div>
              <h5 className="text-xs font-bold uppercase tracking-wider text-slate-400">
                Certifications
              </h5>
              <p className="text-xs text-slate-300 mt-1">
                {data.certifications?.length ? (
                  data.certifications.join(" • ")
                ) : (
                  <EmptyValue text="None" />
                )}
              </p>
            </div>
            <div>
              <h5 className="text-xs font-bold uppercase tracking-wider text-slate-400">
                Languages
              </h5>
              <p className="text-xs text-slate-300 mt-1">
                {data.languages?.length ? data.languages.join(", ") : <EmptyValue text="None" />}
              </p>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

export function ScreeningResultView({ data }) {
  if (!data) return null;

  return (
    <div className="space-y-4">
      <div className="rounded-xl border border-slate-800 bg-slate-900/80 p-4">
        <div className="flex flex-wrap items-center gap-2.5 mb-2">
          <Badge variant={data.decision}>{data.decision?.replace("_", " ")}</Badge>
          <Badge variant={data.eligible ? "eligible" : "not_eligible"}>
            {data.eligible ? "Eligible" : "Not Eligible"}
          </Badge>
        </div>
        <p className="text-sm text-slate-200 leading-relaxed">
          {data.summary || <EmptyValue text="No summary provided." />}
        </p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <div className="rounded-xl border border-slate-800 bg-slate-900/80 p-3.5">
          <div className="text-[11px] uppercase tracking-wider text-slate-400 font-semibold">
            Experience Alignment
          </div>
          <p className="mt-1 text-sm text-slate-200">
            {data.experience_match || <EmptyValue />}
          </p>
        </div>
        <div className="rounded-xl border border-slate-800 bg-slate-900/80 p-3.5">
          <div className="text-[11px] uppercase tracking-wider text-slate-400 font-semibold">
            Education Alignment
          </div>
          <p className="mt-1 text-sm text-slate-200">
            {data.education_match || <EmptyValue />}
          </p>
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <div className="rounded-xl border border-emerald-500/20 bg-emerald-950/20 p-4">
          <h4 className="text-xs font-bold uppercase tracking-wider text-emerald-300 mb-2 flex items-center gap-1.5">
            <CheckCircle2 className="h-3.5 w-3.5" />
            Matched Mandatory ({data.matched_mandatory_skills?.length || 0})
          </h4>
          <div className="flex flex-wrap gap-1.5">
            {data.matched_mandatory_skills?.length ? (
              data.matched_mandatory_skills.map((s, idx) => (
                <span
                  key={idx}
                  className="px-2 py-0.5 rounded bg-emerald-500/15 text-xs text-emerald-200 border border-emerald-500/30"
                >
                  {s}
                </span>
              ))
            ) : (
              <span className="text-xs text-slate-500">None</span>
            )}
          </div>
        </div>

        <div className="rounded-xl border border-rose-500/20 bg-rose-950/20 p-4">
          <h4 className="text-xs font-bold uppercase tracking-wider text-rose-300 mb-2 flex items-center gap-1.5">
            <XCircle className="h-3.5 w-3.5" />
            Missing Mandatory ({data.missing_mandatory_skills?.length || 0})
          </h4>
          <div className="flex flex-wrap gap-1.5">
            {data.missing_mandatory_skills?.length ? (
              data.missing_mandatory_skills.map((s, idx) => (
                <span
                  key={idx}
                  className="px-2 py-0.5 rounded bg-rose-500/15 text-xs text-rose-200 border border-rose-500/30"
                >
                  {s}
                </span>
              ))
            ) : (
              <span className="text-xs text-slate-500">None</span>
            )}
          </div>
        </div>

        <div className="rounded-xl border border-slate-800 bg-slate-900/80 p-4">
          <h4 className="text-xs font-bold uppercase tracking-wider text-sky-300 mb-2">
            Matched Preferred ({data.matched_preferred_skills?.length || 0})
          </h4>
          <div className="flex flex-wrap gap-1.5">
            {data.matched_preferred_skills?.length ? (
              data.matched_preferred_skills.map((s, idx) => (
                <span
                  key={idx}
                  className="px-2 py-0.5 rounded bg-sky-500/15 text-xs text-sky-200 border border-sky-500/30"
                >
                  {s}
                </span>
              ))
            ) : (
              <span className="text-xs text-slate-500">None</span>
            )}
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <div className="rounded-xl border border-slate-800 bg-slate-900/80 p-4">
          <h4 className="text-xs font-bold uppercase tracking-wider text-emerald-300 mb-2">
            Strengths
          </h4>
          {data.strengths?.length ? (
            <ul className="space-y-1 text-sm text-slate-300 list-disc pl-4">
              {data.strengths.map((s, i) => (
                <li key={i}>{s}</li>
              ))}
            </ul>
          ) : (
            <p className="text-xs text-slate-500">None listed.</p>
          )}
        </div>

        <div className="rounded-xl border border-slate-800 bg-slate-900/80 p-4">
          <h4 className="text-xs font-bold uppercase tracking-wider text-amber-300 mb-2">
            Gaps or Concerns
          </h4>
          {data.gaps_or_concerns?.length ? (
            <ul className="space-y-1 text-sm text-slate-300 list-disc pl-4">
              {data.gaps_or_concerns.map((g, i) => (
                <li key={i}>{g}</li>
              ))}
            </ul>
          ) : (
            <p className="text-xs text-slate-500">None listed.</p>
          )}
        </div>
      </div>
    </div>
  );
}

export function InterviewPlanView({ data }) {
  const [categoryFilter, setCategoryFilter] = useState("all");
  const [expandedMap, setExpandedMap] = useState({});

  if (!data) return null;

  const categories = [
    "all",
    "technical",
    "system_design",
    "behavioral",
    "gap_verification",
    "cultural_fit",
  ];
  const questions = data.questions || [];
  const filtered =
    categoryFilter === "all"
      ? questions
      : questions.filter((q) => q.category === categoryFilter);

  const toggleExpand = (idx) => {
    setExpandedMap((prev) => ({ ...prev, [idx]: !prev[idx] }));
  };

  return (
    <div className="space-y-4">
      <div className="rounded-xl border border-slate-800 bg-slate-900/80 p-4 flex flex-wrap items-center justify-between gap-3">
        <div>
          <div className="text-sm font-bold text-white">
            {data.role_title || "Interview Plan"}
            {data.candidate_name ? ` — ${data.candidate_name}` : ""}
          </div>
          {data.interview_focus?.length > 0 && (
            <div className="mt-2 flex flex-wrap gap-1.5">
              {data.interview_focus.map((f, i) => (
                <Badge key={i} variant="info">
                  {f}
                </Badge>
              ))}
            </div>
          )}
        </div>
        <span className="text-xs text-slate-400 font-semibold">
          {questions.length} Question{questions.length === 1 ? "" : "s"}
        </span>
      </div>

      <div className="flex flex-wrap gap-1.5">
        {categories.map((cat) => {
          const count =
            cat === "all" ? questions.length : questions.filter((q) => q.category === cat).length;
          return (
            <button
              key={cat}
              type="button"
              onClick={() => setCategoryFilter(cat)}
              className={`px-3 py-1 rounded-full text-xs font-semibold border transition ${
                categoryFilter === cat
                  ? "bg-sky-600 border-sky-500 text-white"
                  : "bg-slate-900 border-slate-700 text-slate-300 hover:bg-slate-800"
              }`}
            >
              {cat.replace("_", " ")} ({count})
            </button>
          );
        })}
      </div>

      <div className="space-y-3">
        {filtered.map((q, idx) => {
          const isOpen = Boolean(expandedMap[idx]);
          return (
            <div key={idx} className="rounded-xl border border-slate-800 bg-slate-900/80 p-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <span className="text-xs font-bold text-sky-400">Q{idx + 1}</span>
                  {q.skill_targeted && (
                    <span className="text-xs font-semibold text-slate-200">
                      {q.skill_targeted}
                    </span>
                  )}
                </div>
                <div className="flex items-center gap-1.5">
                  <Badge variant={q.difficulty}>{q.difficulty}</Badge>
                  <Badge variant="neutral">{q.category?.replace("_", " ")}</Badge>
                </div>
              </div>
              <p className="mt-2 text-sm text-white font-medium leading-relaxed">{q.question}</p>

              {(q.expected_good_answer || q.follow_up_question) && (
                <div className="mt-3">
                  <button
                    type="button"
                    onClick={() => toggleExpand(idx)}
                    className="inline-flex items-center gap-1 text-xs font-semibold text-sky-400 hover:text-sky-300"
                  >
                    {isOpen ? (
                      <ChevronDown className="h-3.5 w-3.5" />
                    ) : (
                      <ChevronRight className="h-3.5 w-3.5" />
                    )}
                    {isOpen ? "Hide Rubric & Follow-up" : "Show Expected Answer & Follow-up"}
                  </button>
                  {isOpen && (
                    <div className="mt-2 space-y-2 rounded-lg border border-slate-800 bg-slate-950/70 p-3 text-xs">
                      {q.expected_good_answer && (
                        <div>
                          <span className="font-semibold text-emerald-300">Expected Signals: </span>
                          <span className="text-slate-300">{q.expected_good_answer}</span>
                        </div>
                      )}
                      {q.follow_up_question && (
                        <div>
                          <span className="font-semibold text-violet-300">Follow-up: </span>
                          <span className="text-slate-300">{q.follow_up_question}</span>
                        </div>
                      )}
                    </div>
                  )}
                </div>
              )}
            </div>
          );
        })}
      </div>

      {data.evaluation_rubric?.length > 0 && (
        <div className="rounded-xl border border-slate-800 bg-slate-900/80 p-4">
          <h4 className="text-xs font-bold uppercase tracking-wider text-slate-300 mb-2">
            Evaluation Rubric
          </h4>
          <ul className="space-y-1 text-sm text-slate-300 list-disc pl-4">
            {data.evaluation_rubric.map((r, i) => (
              <li key={i}>{r}</li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}

export function RecruitmentEmailView({ data }) {
  const [copiedField, setCopiedField] = useState("");

  if (!data) return null;

  const copyText = async (field, value) => {
    try {
      await navigator.clipboard.writeText(value || "");
      setCopiedField(field);
      setTimeout(() => setCopiedField(""), 1600);
    } catch {
      // Ignore
    }
  };

  return (
    <div className="rounded-xl border border-slate-800 bg-slate-900/80 overflow-hidden">
      <div className="px-4 py-3 border-b border-slate-800 bg-slate-900 flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Badge variant="purple">{data.message_type?.replace("_", " ")}</Badge>
          <span className="text-xs text-slate-400">Draft Preview (Copy to send)</span>
        </div>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => copyText("subject", data.subject)}
            className="inline-flex items-center gap-1 px-2.5 py-1 rounded-md bg-slate-800 hover:bg-slate-700 text-xs text-slate-200"
          >
            {copiedField === "subject" ? (
              <Check className="h-3 w-3 text-emerald-400" />
            ) : (
              <Copy className="h-3 w-3" />
            )}
            Copy Subject
          </button>
          <button
            type="button"
            onClick={() => copyText("body", data.body)}
            className="inline-flex items-center gap-1 px-2.5 py-1 rounded-md bg-sky-600/20 hover:bg-sky-600/30 border border-sky-500/30 text-xs text-sky-200"
          >
            {copiedField === "body" ? (
              <Check className="h-3 w-3 text-emerald-400" />
            ) : (
              <Copy className="h-3 w-3" />
            )}
            Copy Body
          </button>
        </div>
      </div>

      <div className="p-4 space-y-3">
        <div className="text-xs text-slate-400 space-y-1">
          <div>
            <strong className="text-slate-300">To:</strong>{" "}
            {data.recipient_name || "Candidate"}{" "}
            {data.recipient_email ? `<${data.recipient_email}>` : ""}
          </div>
          <div>
            <strong className="text-slate-300">Subject:</strong>{" "}
            <span className="text-white font-semibold">{data.subject}</span>
          </div>
        </div>

        <div className="rounded-lg border border-slate-800 bg-slate-950/70 p-4 text-sm text-slate-200 whitespace-pre-wrap leading-relaxed">
          {data.body}
        </div>

        {data.call_to_action && (
          <div className="text-xs text-sky-300">
            <strong>Call to Action:</strong> {data.call_to_action}
          </div>
        )}

        {data.key_points_included?.length > 0 && (
          <div className="flex flex-wrap gap-1.5">
            {data.key_points_included.map((pt, idx) => (
              <Badge key={idx} variant="neutral">
                {pt}
              </Badge>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
