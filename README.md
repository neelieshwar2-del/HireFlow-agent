# HireFlow AI

HireFlow AI is an AI-powered recruitment automation platform that automates the full hiring workflow using 6 modular Gemini-powered agents orchestrated end-to-end via **LangGraph**.

## Implemented Agents & Orchestration

1. **Agent 01 — Job Description (JD) Analyzer** (`POST /api/analyze-job`)
   Extracts `job_title`, `experience`, `mandatory_skills`, `preferred_skills`, `responsibilities`, `education`, `employment_type`, `location`, and `additional_requirements`.
2. **Agent 02 — Resume Parser** (`POST /api/parse-resume`)
   Extracts `full_name`, `email`, `phone`, `location`, `summary`, `total_experience`, `skills`, `experience`, `education`, `certifications`, `projects`, and `languages` from raw text or `.pdf`, `.docx`, and `.txt` uploads.
3. **Agent 03 — Candidate Screener** (`POST /api/screen-candidate`)
   Evaluates candidate fit against a JD and outputs `decision` (`shortlisted`, `needs_review`, `rejected`), `eligible`, skill matches, strengths, gaps, and summary.
4. **Agent 04 — Candidate Scorer & Ranker** (`POST /api/rank-candidates`)
   Scores (0–100) and deterministically ranks one or more candidates with `overall_score`, `skills_score`, `experience_score`, `education_score`, `recommendation` (`strong_hire`, `consider`, `weak_fit`), highlights, deductions, and rationale.
5. **Agent 05 — Interview Question Generator** (`POST /api/generate-questions`)
   Generates structured interview plans (`technical`, `system_design`, `behavioral`, `gap_verification`, `cultural_fit`) with difficulty levels, expected answers, follow-up prompts, and evaluation rubrics.
6. **Agent 06 — Recruitment Communication** (`POST /api/draft-communication`)
   Drafts tailored candidate emails (`interview_invitation`, `follow_up`, `screening_update`, `offer`, `rejection`) with configurable tone (`professional`, `warm`, `concise`).
7. **LangGraph End-to-End Pipeline** (`POST /api/run-pipeline`)
   Runs Agents 01 → 06 in a stateful `StateGraph` with conditional routing (generating interview questions only for advancing candidates and drafting stage-appropriate emails for all candidates).

Missing details are returned as empty strings (`""`) or empty lists (`[]`) rather than fabricated.

## Technology Stack

- **Language:** Python 3.10+
- **Web Framework:** Flask
- **Orchestration:** LangGraph (`StateGraph`)
- **LLM / AI SDK:** Google Gemini API via official `google-genai` SDK
- **Validation:** Pydantic v2
- **Document Parsing:** `pypdf`, `python-docx`
- **Configuration:** `python-dotenv`
- **Testing:** `pytest`
- **Planned Integrations:** MongoDB, React + Tailwind CSS

## Project Structure

```text
HireFlow/
├── app/
│   ├── __init__.py                   # Flask application factory and error handlers
│   ├── __main__.py                   # Entry point for `python -m app`
│   ├── routes.py                     # Browser UI (/) & API endpoints
│   ├── templates/
│   │   └── index.html                # Interactive 7-tab browser UI
│   ├── agents/
│   │   ├── __init__.py
│   │   ├── base.py                   # Shared BaseGeminiAgent, exceptions, and validators
│   │   ├── jd_analyzer.py            # Agent 01: JDAnalyzerAgent & JobAnalysis
│   │   ├── resume_parser.py          # Agent 02: ResumeParserAgent & ParsedResume
│   │   ├── candidate_screener.py     # Agent 03: CandidateScreenerAgent & ScreeningResult
│   │   ├── candidate_ranker.py       # Agent 04: CandidateRankerAgent & RankingResult
│   │   ├── interview_generator.py    # Agent 05: InterviewGeneratorAgent & InterviewPlan
│   │   └── communication_agent.py    # Agent 06: CommunicationAgent & RecruitmentEmail
│   └── services/
│       ├── __init__.py
│       ├── document_parser.py        # PDF, DOCX, and TXT text extraction
│       └── pipeline.py               # LangGraph HireFlowPipeline orchestration
├── tests/
│   ├── __init__.py
│   ├── test_jd_analyzer.py
│   ├── test_resume_parser.py
│   ├── test_candidate_screener.py
│   ├── test_candidate_ranker.py
│   ├── test_interview_generator.py
│   ├── test_communication_agent.py
│   └── test_pipeline.py
├── .env                              # Local environment variables (ignored by Git)
├── .env.example                      # Environment variable template
├── .gitignore
├── requirements.txt
└── README.md
```

## Installation & Environment Configuration

1. Create and activate `.venv`, then install dependencies:
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```
2. Configure [.env](.env) using [.env.example](.env.example):
   ```env
   GEMINI_API_KEY=your_gemini_api_key_here
   GEMINI_MODEL=gemini-3.5-flash-lite
   ```

## Running the Flask Server

```powershell
.\.venv\Scripts\python.exe -m flask --app app run --debug
```

Open `http://127.0.0.1:5000/` in your browser to use the interactive 7-tab UI covering Agents 01–06 and the full LangGraph pipeline.

## API Endpoints

- `GET /api/health` — Service health check (`200 OK`)
- `POST /api/analyze-job` — JSON `{"job_description": "..."}`
- `POST /api/parse-resume` — JSON `{"resume_text": "..."}` or multipart `file` (`.pdf`, `.docx`, `.txt`)
- `POST /api/screen-candidate` — JSON `{"job_description": ..., "resume": ...}` or multipart `job_description` + `file`
- `POST /api/rank-candidates` — JSON `{"job_description": ..., "candidates": [...]}` or multipart `job_description` + `files`
- `POST /api/generate-questions` — JSON `{"job_description": ..., "resume": ..., "question_count": 6}` or multipart `job_description` + `file`
- `POST /api/draft-communication` — JSON `{"message_type": "...", "job_description": ..., "candidate": ..., "tone": "professional"}`
- `POST /api/run-pipeline` — JSON `{"job_description": ..., "candidates": [...]}` or multipart `job_description` + `files`

Error status codes: `400 Bad Request`, `415 Unsupported Media Type`, `502 Bad Gateway`, `503 Service Unavailable`.

## Running Tests

All 146 automated tests mock Gemini responses and run offline without consuming API credits:

```powershell
.\.venv\Scripts\python.exe -m pytest -v
```
