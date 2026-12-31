# ResearchAI — Project Dossier and Report Source

> **Purpose:** This document is the project-grounded reference for understanding ResearchAI and preparing a university final-year project report. It describes the repository as inspected on **7 December 2026**. It is not a claim that the system is production-ready, scientifically validated, or equivalent to a completed 60–70 page university report.
>
> **Academic integrity:** No measured model-quality results, expert-review scores, completed experiments, user-study outcomes, or commercial revenue are claimed here. Where the source code contains an experimental design, simulated values, placeholder output, or planned feature, this dossier labels it as such. A student report must replace the author/institution placeholders and add only verified, locally collected evidence.

---

## Project identity

| Item | Description |
|---|---|
| Project name | ResearchAI |
| Expanded product description | AI-assisted academic research workflow and experimental autonomous-research prototype |
| Project type | Full-stack web application and research-assistance prototype |
| Primary users | Students, early-career researchers, and supervisors reviewing a proposed research direction |
| Frontend | Next.js App Router, React, TypeScript |
| Backend | FastAPI, Python, Pydantic |
| AI provider | Groq API, selected through backend settings |
| Literature sources | arXiv, Semantic Scholar, and Crossref in the multi-source backend search; arXiv in the guided UI search |
| Data storage | SQLAlchemy database for project-oriented data; browser local storage for guided workflow state; in-memory history store |
| Main output | A structured IEEEtran research-proposal draft, not a completed empirical research paper |
| Repository shape | This workspace contains the `researchai` application directory, plus workspace-level files |
| Report metadata | Student name, university, department, supervisor, and submission date must be supplied by the student |

## Executive summary

ResearchAI is a web-based academic research companion intended to help a researcher move from an initial topic to a structured, reviewable proposal. Its visible guided workflow provides four stages: find candidate papers, identify candidate gaps, formulate research problems, and generate an IEEEtran-formatted proposal draft. Supporting dashboard tools provide an AI tutor, citation formatting, and a history view.

The application separates the user interface from the research and model services. A Next.js frontend handles the landing page, authentication screens, dashboard, and a same-origin API proxy. A FastAPI backend exposes both the guided workflow endpoints and a newer project-oriented research pipeline. The backend uses arXiv for the basic paper search, adds Semantic Scholar and Crossref through a separate multi-source literature service, stores project-oriented entities through SQLAlchemy, and can call Groq for language-model tasks. The project-oriented literature service can parse uploaded PDFs, divide text into section-aware chunks, retrieve passages with a BM25 plus TF-IDF/SVD-based hybrid score, and ask an LLM to extract structured evidence.

The two product layers must not be conflated:

1. **Guided research workflow:** The existing dashboard pages implement the student-facing four-step flow and standalone tools. Its working session state is held in the user's browser local storage.
2. **Autonomous-research backend prototype:** The backend includes project records, agent classes, a LangGraph workflow, literature/evidence services, hypotheses, experiment specifications, and a critic. This is experimental backend capability. The current visible dashboard does not expose a complete autonomous-project interface, and the current autonomous cycle does not execute generated experiment code or produce genuine benchmark results.

The system is designed as a **research assistant**, not an authority on scientific truth. Candidate gaps, LLM-generated text, abstract-derived evidence, retrieval rankings, and contribution suggestions require human verification. Its draft generator specifically uses an Evaluation Plan rather than invented empirical Results. The originality review added to the draft flow inventories supplied sources, displays exact shared words as reading cues, and provides researcher-led comparison prompts. It does not measure semantic similarity or certify novelty.

## 1. Background and problem statement

### 1.1 Background

Academic project work requires a student to search literature, read and compare prior work, formulate an answerable research problem, plan a reproducible methodology, and document the proposed contribution. These activities are fragmented across search engines, PDFs, note-taking tools, reference managers, writing environments, and AI assistants. A student may therefore find it difficult to keep a proposed problem connected to the sources that motivated it.

ResearchAI explores a unified workflow that keeps literature discovery and proposal drafting in one application. It combines conventional web application components with language-model-assisted tasks and structured research records. It also offers a prototype evidence pipeline intended to connect statements to source excerpts.

### 1.2 Problem statement

Students who are beginning a research project often lack a guided and traceable path from a topic to a defensible research proposal. Search results, candidate limitations, research questions, evaluation plans, and draft sections can be kept in separate tools, making it difficult to inspect how one decision follows from another. A drafting tool that generates confident prose without source checks also risks unsupported claims, fabricated findings, or exaggerated novelty.

The project addresses this workflow problem by providing a guided application for literature discovery and proposal development, while surfacing evidence and verification tasks. It does **not** solve the broader problem of proving scientific novelty or guaranteeing correctness.

### 1.3 Proposed solution

ResearchAI provides:

- A web interface for a four-stage research workflow.
- Backend APIs for paper search, gap analysis, problem generation, draft creation, tutoring, and citation formatting.
- A project-oriented backend prototype for importing literature, uploading PDFs, retrieving relevant chunks, extracting evidence, and orchestrating research-planning agents.
- Human verification cues and explicit limits around evidence, novelty, and experimental results.

### 1.4 Project objectives

The objectives represented by the implementation are:

1. Provide a usable web interface for moving from a research topic to a paper-backed proposal draft.
2. Retrieve paper metadata from literature services and make selected sources available to later workflow steps.
3. Generate candidate research gaps and problem statements, with structured context and validation where implemented.
4. Produce a proposal draft in IEEEtran LaTeX structure without presenting unrun experiments as completed research.
5. Add a source-aware originality review that encourages manual comparison and records researcher notes locally.
6. Explore a modular agent pipeline for planning, literature search, evidence extraction, gap analysis, hypothesis generation, experiment design, and critique.
7. Record known limitations and identify measurable evaluation work required before making quality claims.

### 1.5 Scope

**Included in the repository**

- Next.js web application with landing, sign-in, terms/privacy, and dashboard pages.
- Supabase-based frontend authentication flow and authenticated frontend-to-backend proxy.
- FastAPI backend with the guided workflow routers.
- Project-oriented database entities and project/literature/autonomous routes.
- arXiv search, multi-source search clients, PDF text extraction, chunking, retrieval, and evidence extraction services.
- Groq-backed LLM abstraction and deterministic or scaffold-based paths in several workflows.
- Tests for backend foundations, paper search, gap analysis, problem generation, draft generation, literature/RAG, and agentic components.
- IEEEtran LaTeX generation, optional local PDF compilation, and `.tex` download.

**Not established by the repository**

- Publication acceptance, scientific correctness, or proof that a generated gap is novel.
- A validated end-to-end autonomous scientist that independently runs experiments and reports genuine findings.
- A completed user study, expert study, or benchmark with published results.
- A production-ready multi-tenant backend security model.
- Persistent cross-device storage for the guided browser workflow or persistent history.
- A subscription/payment system, paid plan, billing provider, or actual revenue.
- A finished 60–70 page university report; this document is source material for preparing one.

## 2. System overview

### 2.1 Major product modules

| Module | What the code implements | User-facing availability |
|---|---|---|
| Landing and product pages | Product overview, feature descriptions, sign-in navigation, terms and privacy pages | Frontend |
| Paper Finder | arXiv keyword search, metadata cards, result selection | Dashboard |
| Gap Identifier | Candidate gap analysis and thematic clusters from selected paper data | Dashboard |
| Problem Generator | Per-gap structured research problem generation and validation | Dashboard |
| Draft Generator | Seven-section proposal, IEEEtran LaTeX, `.tex`/optional PDF downloads | Dashboard |
| Originality Stress Test | Source inventory, shared-word cues, comparison questions, locally saved researcher notes | Draft dashboard |
| AI Tutor | Research-oriented chat with configured LLM and fallback responses | Dashboard |
| Citation formatter | APA, IEEE, MLA, and BibTeX-style output from supplied metadata | Dashboard |
| History | Workflow history endpoint and history dashboard | Dashboard; history backend store is in-memory |
| Project API | Create/list/read/update-status/delete project operations | Backend API |
| Multi-source literature | arXiv, Semantic Scholar, Crossref search and metadata aggregation | Backend API |
| PDF literature ingestion | Upload a paper PDF, extract page text, chunk it, and index it | Backend API |
| Evidence extraction | Generate structured evidence candidates linked to paper/chunk references | Backend API |
| Autonomous research cycle | LangGraph workflow from plan through critic review, with persistence of selected outputs | Experimental backend API |
| Experiment execution | Experiment schema/design generation exists, but an integrated safe execution and empirical-results pipeline is not demonstrated by the current autonomous endpoint | Not a completed feature |

### 2.2 Guided workflow

#### Step 1 — Paper Finder

The dashboard accepts a topic or keyword query and requests the `/papers/search` endpoint. The current guided endpoint queries arXiv and returns paper identifiers, titles, abstracts, authors, years, URLs, and related metadata. The user selects papers to carry into gap analysis. A separate backend endpoint supports a broader multi-source search, but that is not the same as the dashboard's arXiv search.

#### Step 2 — Gap Identifier

The selected papers and research topic are passed to `/gaps/analyze`. The router can attempt to obtain full text for eligible papers and uses supplied paper abstracts and evidence. With an available Groq model, it requests candidate gaps and themes; without usable AI output it uses deterministic text-analysis fallbacks. These are candidate gaps for a researcher to verify, not automatically verified claims about the entire field.

#### Step 3 — Problem Generator

The `/problems/generate` route constructs context for each gap from the research topic and supplied paper data. It attempts to return an individual structured problem statement and objective for each gap. Validation helpers check output structure and unsupported details; fallback or error behavior is used according to the particular generation path. Outputs should be reviewed against source papers before being treated as research questions.

#### Step 4 — Draft Generator

The `/draft/generate` route accepts a problem statement, selected references, and an optional author. It produces:

1. Abstract
2. Introduction
3. Literature Review
4. Methodology
5. Evaluation Plan
6. Conclusion
7. Future Work

The Evaluation Plan describes experiments to conduct; the generator is not intended to create empirical findings. The API reports whether generation used AI, a mixture of AI and scaffolding, or templates. `.tex` is available for download. PDF output depends on `pdflatex`; if it is unavailable, the endpoint responds with LaTeX instead, and the frontend identifies that fallback.

The **Originality Stress Test** accompanies the proposal. It counts supplied sources, abstracts, and bibliographic metadata, surfaces exact shared terms between problem text and source text, and gives the researcher prompts to compare the closest work and specify a falsifiable contribution. It does not use a semantic search model, compute a validated novelty metric, or certify originality. Notes are saved in browser local storage and are not submitted as verified evidence.

### 2.3 Standalone dashboard tools

- **AI Tutor:** sends the current question and recent conversation turns to the backend; an LLM response is used when available, otherwise keyword-oriented fallback guidance is provided.
- **Citation formatter:** formats supplied bibliographic details in APA, IEEE, MLA, and BibTeX forms. The formatter cannot fill in missing or incorrect bibliographic metadata by itself.
- **History:** requests workflow history. The backend's simple history store is in memory; it is not a durable audit log.

### 2.4 Experimental project-oriented research pipeline

The backend contains a second, more ambitious research workflow for a project record. Its LangGraph orchestrator defines the following stages:

1. **Plan:** create a structured research plan with objectives, search queries, needed evidence, candidate experiments, and evaluation metrics.
2. **Literature:** query the multi-source aggregator, then deduplicate and limit the candidate papers.
3. **Evidence:** request structured claims from selected paper text. The current orchestrator uses abstracts as its chunks in this stage.
4. **Gaps:** propose research gaps from the research question, paper set, and extracted evidence.
5. **Hypotheses:** generate candidate hypotheses and select the first candidate in state as the approved hypothesis field.
6. **Experiment design:** produce an experiment specification and mark the project as awaiting approval.
7. **Critic review:** request a structured review report; a revision result may route back to hypothesis generation for a limited number of iterations.

The `/autonomous/run-cycle` route queues a background task and stores selected outputs in the database. `/autonomous/trace/{project_id}` returns active in-memory state when available or a summary from persisted project state. `/autonomous/approve` changes project status based on the submitted decision. In the current code, this is a prototype: the run-cycle path does not execute the generated experiment script and does not create valid measured results. Some project routes also need access-control hardening before they should be exposed to untrusted clients.

## 3. Architecture and technology

### 3.1 High-level architecture

```text
Browser
  ├─ Next.js App Router user interface
  ├─ Supabase authentication cookies
  ├─ localStorage guided-workflow session
  └─ /api/proxy/[...path]
       ├─ validates the Supabase user on the server
       ├─ forwards the request and X-User-Id
       └─ streams JSON, LaTeX, or PDF responses
             ↓
       FastAPI application
         ├─ guided pipeline routers
         ├─ project/literature/autonomous routers
         ├─ Groq-backed LLM provider
         ├─ arXiv / Semantic Scholar / Crossref clients
         ├─ PDF parsing, chunking, retrieval, evidence extraction
         └─ SQLAlchemy models and configured database
```

### 3.2 Frontend stack

| Technology | Role |
|---|---|
| Next.js 16 App Router | Page routing, server components, frontend API proxy |
| React 19 | Interactive dashboard and forms |
| TypeScript 5 | Frontend language and type checking |
| Tailwind CSS 4 | CSS toolchain; much of the UI styling is also expressed in component styles |
| `@supabase/ssr` | Server-side Supabase cookie/session handling |
| `@supabase/supabase-js` | Browser auth client |
| Lucide React | Icon library dependency |
| Vercel configuration | Frontend deployment configuration is present; deployment success is not asserted here |

Frontend routes currently include `/`, `/login`, `/terms`, `/privacy`, `/auth/callback`, `/api/proxy/[...path]`, and dashboard pages `/dashboard/finder`, `/dashboard/gaps`, `/dashboard/problems`, `/dashboard/draft`, `/dashboard/tutor`, `/dashboard/publish`, and `/dashboard/history`.

### 3.3 Backend stack

| Technology | Role |
|---|---|
| Python | Backend language; repository requirements target a modern Python environment |
| FastAPI | HTTP API framework and OpenAPI documentation |
| Uvicorn | ASGI development/server runner |
| Pydantic / pydantic-settings | Request/response validation and environment configuration |
| SQLAlchemy | Database models, sessions, and queries |
| SQLite by default | Local database configuration; the URL can be changed for supported SQLAlchemy databases |
| Groq SDK | Calls configured Groq language models |
| httpx | Async external literature-service requests |
| LangGraph | Experimental stateful autonomous research graph |
| pypdf | Text extraction from PDF files |
| scikit-learn / NumPy | TF-IDF, dimensionality reduction, vector representations, and numerical calculations |
| rank-bm25 | Lexical BM25 scoring in hybrid retrieval |
| pytest | Backend tests |
| python-multipart | Multipart PDF upload handling |

The exact full package snapshot is recorded in `researchai/backend/requirements.lock.txt`; direct dependency ranges are listed in `researchai/backend/requirements.txt`. The frontend package versions and scripts are listed in `researchai/frontend/package.json`.

### 3.4 External services and integrations

| Integration | Purpose | Important constraint |
|---|---|---|
| arXiv Atom API | Basic dashboard paper search and one source in multi-source literature search | The service may throttle requests; no repository-level quota management is established |
| Semantic Scholar | Enrich and expand project-oriented literature search | Service availability and returned fields can vary |
| Crossref | Search publication metadata | Metadata may be incomplete or contain duplicates |
| Groq | LLM-assisted generation and structured outputs | Requires a valid key, an accessible model, and rate/cost management |
| Supabase Auth | Frontend sign-in/session management | The backend must independently authorize data access in a production deployment |
| LaTeX / `pdflatex` | Optional local compilation of generated LaTeX | Not guaranteed to be installed; `.tex` is the fallback |
| Vercel | Frontend deployment target/configuration | A deployment configuration is not proof of a deployed or secured production system |

### 3.5 AI and retrieval methods: what is actually implemented

#### LLM provider

`services/llm.py` provides an abstract provider interface, a Groq provider, a mock provider, and a Pydantic structured-output helper. The helper adds a schema instruction, parses JSON, validates with Pydantic, and retries invalid structured output. Shared Groq requests use the configured timeout (20 seconds by default), disable the SDK's automatic retries, and cap in-flight requests at two so a 429 does not trigger long SDK backoff waits. Draft generation requests all seven sections in one model call and validates/falls back per section. Problem generation is limited to two concurrent calls and cancels queued gaps after a provider failure. These controls improve responsiveness but cannot override rate limits set by the Groq account; HTTP 429 responses are now returned with Groq's rate-limit message and `Retry-After` header when provided. Token and estimated usage fields are represented in the provider response. The price formula in the code is an approximation, not a verified billing statement.

Guided routers call Groq through the shared request helper and retain feature-specific fallback or error behavior. The active default model is configured in backend settings (`GROQ_MODEL`, defaulting to `openai/gpt-oss-20b`). Legacy model-family settings are redirected to this supported default. Model availability and behavior can change; configure and verify the model for the user's own Groq account rather than relying on this default.

#### Literature aggregation

The project-oriented aggregator launches searches to arXiv, Semantic Scholar, and Crossref concurrently. It merges results, uses DOI/identifier checks and title similarity to remove likely duplicates, enriches some fields, optionally filters by minimum year, and ranks by abstract availability, citation count, and PDF URL availability. Ranking is a heuristic, not a calibrated relevance score or systematic-review ranking.

#### PDF parsing and chunking

The PDF parser extracts text per page with pypdf and attempts to label sections with regular-expression patterns. It is text extraction, not OCR; scanned/image-only papers may have no useful extracted text. The chunker uses a default 150-word window with 30-word overlap and carries page/section metadata.

#### Hybrid retrieval

The retrieval implementation combines:

- BM25 lexical scores from `rank-bm25`.
- Text vectors produced by TF-IDF with unigram/bigram terms and Truncated SVD reduction.
- A weighted linear score (default equal weights) after score normalization.
- Optional exact section filtering and a top-k result limit.

Despite the service class terminology, this is not a pretrained neural embedding service. The vector representation is a corpus-fitted TF-IDF/SVD transformation. The code comment mentions reciprocal-rank fusion, but the currently visible score formula is a normalized weighted sum; do not describe it as a tested RRF implementation.

#### Evidence extraction and critique

The evidence agent asks the configured LLM for structured claim, excerpt, evidence-type, confidence, citation, and page fields. If the structured call fails, a sentence heuristic creates candidate evidence records. The fallback's confidence/type labels are not independently validated. The critic similarly asks an LLM for a structured report and has a deterministic fallback. These are quality-assistance mechanisms, not peer review by a human expert.

#### Originality Stress Test

The test uses simple exact whole-word matching over the supplied problem text and each paper's title plus abstract. It displays the matching terms as a reading aid. It is not semantic similarity, an exhaustive literature search, novelty scoring, plagiarism analysis, or originality certification.

## 4. Data model and state

### 4.1 SQLAlchemy entities

The project-oriented model set includes:

| Entity | Purpose and representative fields |
|---|---|
| `Project` | Owner identifier, title, research question, domain, lifecycle status, plan, quality score, timestamps |
| `Paper` | Project-linked paper metadata including authors, abstract, year, DOI, URL, source, citation count, and PDF URL |
| `PaperChunk` | Parsed text chunks with paper, page, section, metadata, and optional stored vector |
| `Evidence` | Claim, supporting text, evidence type, confidence, citation, paper/chunk links |
| `ResearchGap` | Category, description, supporting papers/evidence, confidence and a novelty-related field |
| `Hypothesis` | Statement, motivation, outcomes, variables, dataset, baselines, metrics, risks, and status |
| `Experiment` | Proposed experiment metadata, code field, dataset/configuration, seed, status, logs, timestamps |
| `ExperimentResult` | Per-experiment metric value, optional baseline, delta, artifact path |
| `AgentRun` | Agent identifier, input/output JSON, status, latency, usage, errors |
| `Citation` | Project-linked formatted reference and style metadata |

These are schema/model capabilities. Their presence does not imply that every entity is populated by the current UI or that every experiment is executed.

### 4.2 Persistence boundaries

| Data | Current storage | Lifetime/limitation |
|---|---|---|
| Guided workflow topic, papers, gaps, problems, draft, originality notes | Browser `localStorage` key `researchai_session` | Persists in that browser profile; clearing browser storage removes it; not synchronized across devices |
| Gap-selection signature | Browser `sessionStorage` | Session-scoped cache guard |
| Project-oriented entities | SQLAlchemy database, SQLite by default | Persists across backend restarts when using a durable database/file |
| History endpoint records | Python in-memory store | Lost when backend process restarts |
| Active autonomous state cache | Python process memory | Not a durable job queue; lost on restart and not shared across instances |
| PDF chunks/evidence/project outputs | SQLAlchemy models when the corresponding route commits them | File storage for original uploaded PDFs is not established by the inspected route; do not claim durable object storage |

### 4.3 Project lifecycle vocabulary

The `ProjectStatus` enum defines statuses spanning project creation, planning, literature search, evidence and gap analysis, hypothesis generation, experiment design, awaiting approval, execution, evaluation, verification, report generation, completion, failure, and pause. An enum describes allowed vocabulary; it does not prove that the entire lifecycle is operational end-to-end.

## 5. Backend API reference

FastAPI exposes Swagger UI at `/docs` and ReDoc at `/redoc` when the service is running.

### 5.1 Health and guided workflow endpoints

| Method and path | Purpose |
|---|---|
| `GET /` | Basic service health and version payload |
| `GET /papers/search` | Search arXiv for paper results |
| `POST /gaps/analyze` | Analyze supplied paper context and return candidate gaps/clusters |
| `POST /problems/generate` | Generate structured problem statements from supplied gaps and context |
| `POST /draft/generate` | Return proposal sections, LaTeX, generation mode, and originality-review data |
| `POST /draft/tex` | Generate and return a `.tex` attachment |
| `POST /draft/pdf` | Compile to PDF if `pdflatex` is present; otherwise return LaTeX |
| `POST /tutor/chat` | Answer a research question with conversation context |
| `POST /publish/cite` | Format supplied paper metadata in a requested citation style |
| `GET /history` | Return history for the supplied user identifier; in-memory only |

### 5.2 Project-oriented endpoints

| Method and path | Purpose |
|---|---|
| `POST /projects/` | Create a project record |
| `GET /projects/` | List project records associated with the forwarded user identifier |
| `GET /projects/{project_id}` | Retrieve a project summary and related entity counts |
| `PATCH /projects/{project_id}/status` | Change a project status |
| `DELETE /projects/{project_id}` | Delete a project |
| `POST /literature/search` | Search the multi-source literature aggregator |
| `POST /literature/import` | Import supplied paper records into a project and create abstract chunks |
| `POST /literature/upload-pdf` | Parse a PDF for a project paper and create chunks |
| `POST /literature/retrieve` | Retrieve project chunks using the hybrid lexical/vector scoring |
| `POST /literature/extract-evidence` | Extract candidate evidence records for a project |
| `GET /literature/graph/{project_id}` | Build a project/paper/evidence/gap/hypothesis graph payload |
| `POST /autonomous/run-cycle` | Enqueue the current experimental research workflow as a background task |
| `GET /autonomous/trace/{project_id}` | Retrieve available in-memory trace or persisted project summary |
| `POST /autonomous/approve` | Update status according to an approval decision |

The API list describes registered routes, not a guarantee of production security or complete frontend integration. In particular, access control must be enforced at the backend for every object and operation.

## 6. User interface, identity, and request flow

### 6.1 Authentication flow

The frontend uses Supabase SSR helpers. Dashboard layout checks the current user server-side and redirects unauthenticated visitors to `/login`. The OAuth callback exchanges a code for a session. A Next.js proxy refreshes cookies. Dashboard requests go to `/api/proxy/[...path]`; that route checks the Supabase user, forwards requests to the configured backend URL, and adds `X-User-Id`.

This architecture protects the browser-to-API path when routed through the frontend. It does **not** make a directly reachable backend secure by itself. A caller can forge an `X-User-Id` header unless the backend verifies the caller's identity using a trusted credential or token. Several project operations retrieve or mutate rows by project ID without consistently checking that the project belongs to the authenticated user. Treat direct backend access as unsafe until backend authentication, authorization, project ownership checks, and deployment controls are implemented and tested.

### 6.2 Browser workflow state

The guided workflow uses `researchai_session` in local storage to pass selected papers, topic, gaps, clusters, problems, generated draft, and originality notes between pages. This makes the prototype convenient without requiring a database write for every step, but it does not provide collaborative projects, server-side backup, cross-device continuity, or a compliance-grade audit trail.

### 6.3 UI design

The frontend uses a responsive dashboard with a step-based sidebar and product landing pages. CSS variables define visual tokens; the actual themes are controlled by page/layout markup and global CSS. The dashboard styles currently use the light academic theme in the dashboard wrapper in the inspected implementation, while root CSS tokens define a dark default theme. The project report should describe observed styling only after running the application if screenshots are used.

## 7. Configuration and local setup

### 7.1 Prerequisites

- Python version supported by the selected backend dependencies (the setup guide targets Python 3.11 or newer).
- Node.js version supported by Next.js 16 (use a current supported LTS release; Next.js 16 requires a modern Node runtime).
- npm.
- Optional Groq API key and a model available to that account.
- Supabase project and configured sign-in providers for authenticated dashboard use.
- Optional `pdflatex` if local PDF compilation is desired.

Do not copy real API keys, Supabase secrets, cookies, or private credentials into documentation, screenshots, source control, or an external model prompt.

### 7.2 Backend setup — Windows PowerShell

```powershell
Set-Location .\researchai\backend
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.lock.txt
```

Create or edit `researchai/backend/.env` locally. Use placeholders in shared material:

```env
GROQ_API_KEY=replace_with_your_own_key
GROQ_MODEL=openai/gpt-oss-20b
DATABASE_URL=sqlite:///./researchai.db
CORS_ALLOWED_ORIGINS=http://localhost:3000
```

Start the backend:

```powershell
uvicorn main:app --reload --port 8000
```

The local API is expected at `http://localhost:8000`. Verify `/` and `/docs`.

### 7.3 Frontend setup — Windows PowerShell

In another terminal:

```powershell
Set-Location .\researchai\frontend
npm install
```

Configure `researchai/frontend/.env.local` using the variable names in `.env.example`:

```env
NEXT_PUBLIC_SUPABASE_URL=https://your-project.supabase.co
NEXT_PUBLIC_SUPABASE_ANON_KEY=replace_with_your_own_anon_key
NEXT_PUBLIC_API_URL=http://localhost:8000
```

Start the frontend:

```powershell
npm run dev
```

Open `http://localhost:3000`. To use authenticated dashboard pages, configure Supabase redirect URLs and providers for the local frontend URL. Keep secrets in local environment files or a deployment secret store; never paste secret values into this README.

### 7.4 Useful validation commands

From `researchai/backend`:

```powershell
pytest -q
```

From `researchai/frontend`:

```powershell
npx tsc --noEmit
npm run lint
npm run build
```

The commands above are validation instructions, not a claim that every command currently passes. Capture command output and environment versions when reporting evaluation outcomes.

## 8. Testing and evaluation

### 8.1 Existing automated test areas

The backend tests include:

- Application setup and foundational behavior.
- Paper-search parsing and error paths.
- Gap-analysis behavior.
- Problem-generation validation and fallbacks.
- Draft structure, LaTeX output, citation safeguards, and AI/scaffold status.
- Literature and RAG services.
- Agentic research component behavior.

LLM and external service interactions should be mocked in tests where practical. Unit tests can verify that the application validates and formats results; they cannot establish that an LLM's scientific claims are true.

### 8.2 Snapshot of the last local full-suite run

In the preceding implementation session, the full backend test run reported **39 passed and 1 failed**. The remaining failure was in `tests/test_papers.py`: the assertion expected only six paper fields, while the current endpoint also returned `pdf_url` and `source`. That mismatch should be resolved by deciding the intended response contract and updating the test or API deliberately, then rerunning the suite. This is a snapshot from the current workspace, not a statement about later revisions or other machines.

The focused draft tests after the originality-review changes reported **8 passed**. Frontend TypeScript `npx tsc --noEmit` reported success. Scoped ESLint checks required disabling rules for pre-existing findings, so the project should not be described as lint-clean based on that run.

### 8.3 Recommended academic evaluation

An academically defensible evaluation should test the product rather than repeat generated claims. A proposed evaluation can include:

1. **Dataset design:** Create a fixed collection of papers and research questions across defined domains. Record inclusion criteria and source identifiers.
2. **Reference ground truth:** Have qualified reviewers independently annotate relevant evidence, known limitations, and plausible gaps. Resolve disagreements and report reviewer agreement.
3. **Baseline comparison:** Compare the structured ResearchAI workflow against a defined baseline, such as a generic single-prompt assistant or a manual workflow. Keep model version, input sources, prompt, and token budget controlled.
4. **Scoring rubric:** Score evidence traceability, factual support, specificity, relevance, problem-objective alignment, citation correctness, reproducibility, and usefulness. Blind reviewers to output condition where practical.
5. **System metrics:** Report response latency, failure rate, fallback frequency, generated token counts when available, estimated API usage, and schema/LaTeX validity.
6. **Safety/integrity metrics:** Measure unsupported-claim rate, unverified citation rate, fabricated-results incidence, duplicate-gap rate, and the percentage of outputs requiring major correction.
7. **Usability study:** If participants are recruited, obtain required university approval/consent, define tasks, protect participant data, and report sample size and limitations.
8. **Reproducibility:** Archive prompts, model/version, code revision, dependency lock, anonymized test inputs, analysis scripts, and dated test output where permitted.

Do not invent datasets, participants, reviewer scores, p-values, accuracy, cost, response-time averages, or user satisfaction. Report “not evaluated” when there is no evidence.

## 9. Limitations, risks, and responsible use

### 9.1 Research and model limitations

- LLM responses can be inaccurate, incomplete, biased, or inconsistent.
- Abstract-only context cannot support claims that require full-paper evidence.
- The candidate-gap workflow cannot certify that a gap is absent from the wider literature.
- Exact word overlap in the originality review is only a navigation cue, not semantic matching.
- Citation formatting does not verify that the paper exists or that the metadata is correct.
- A structured schema or confidence number does not itself guarantee factual correctness.
- PDF text extraction may fail on scanned, malformed, encrypted, or image-only PDFs and can lose layout/table context.
- Literature services can have rate limits, outages, uneven metadata, and coverage biases.

### 9.2 Engineering and deployment limitations

- The guided workflow is browser-local; it is not a durable collaborative workspace.
- The history endpoint and live autonomous trace cache are in memory.
- SQLite is the local default, but production migration, schema migrations, backup, monitoring, and operational procedures are not documented as complete.
- CORS is configured from an explicit origin list, but CORS is not authentication.
- Backend user identity currently relies on a forwarded header pattern; a public deployment must not trust an unverified identity header.
- Project endpoints require comprehensive per-user object-level authorization and access checks.
- Upload limits, file-type checks, malware scanning, rate limits, abuse protection, and retention policies require production review.
- LLM requests may send user research text and paper excerpts to an external provider; disclose this, minimize data, and obtain consent as required.
- Optional PDF compilation requires operating-system tools and needs resource limits before use with untrusted inputs.
- No complete CI/CD, production monitoring, incident response, or service-level objective is asserted here.

### 9.3 Academic and ethical use

Use the system as a brainstorming, organization, and drafting aid. Read the original publications, verify each quotation and citation, check institutional rules on AI use, disclose assistance where required, and write the final analysis in the student's own scholarly voice. Do not submit generated text as evidence that experiments were conducted.

## 10. Product differentiation and future commercial direction

### 10.1 Current defensible product direction

The most credible differentiator currently represented in the code is not “AI writes a paper.” It is the attempt to preserve a reviewable chain from a research topic through selected sources, candidate evidence, research gaps, problem statements, proposal sections, and explicit verification questions. The originality stress test operationalizes this direction by asking users to compare specific selected sources and record why their contribution differs.

That direction is a product hypothesis, not a validated competitive advantage. It should be evaluated with researchers and compared against existing research assistants before claiming uniqueness or market leadership.

### 10.2 Monetization is future work only

There is **no billing or revenue implementation** in the repository. Possible future business models to investigate—not features currently delivered—include:

- **Freemium individual plan:** limited project count or monthly literature/LLM usage, with paid higher limits and exports.
- **Research-team workspace:** shared projects, version history, comments, supervisor review, and persistent evidence ledgers.
- **University or lab license:** organization administration, privacy controls, and institution-managed workspaces.
- **Usage-based services:** transparent charges for external model inference or document processing, with user-visible cost estimates and limits.
- **Premium integrations:** reference-manager import/export, collaboration, and reproducibility tooling if licensing and demand support them.

Before any commercialization, validate willingness to pay, unit economics, Groq/provider terms, literature-source terms, privacy obligations, accessibility, student affordability, and the value of a persistent evidence workflow. Do not claim revenue, paying customers, or a business model as already implemented.

## 11. Repository map

```text
researchai/
├── backend/
│   ├── main.py                     # FastAPI app, lifecycle, CORS, tracing, router registration
│   ├── config.py                   # Environment-backed application settings
│   ├── database.py                 # SQLAlchemy engine, sessions, initialization
│   ├── db.py                       # Guided history store
│   ├── models/entities.py          # Project, paper, evidence, experiment, and related ORM models
│   ├── schemas/research.py         # Typed research, evidence, experiment, and project schemas
│   ├── routers/                    # Project, literature, autonomous, guided workflow endpoints
│   ├── agents/                     # Planner, gap, hypothesis, experiment, critic, orchestrator
│   ├── services/llm.py             # Groq/mock provider and structured-output helper
│   ├── services/literature/        # arXiv, Semantic Scholar, Crossref, aggregator
│   ├── services/rag/               # PDF extraction, chunking, retrieval, evidence extraction
│   ├── prompts/                    # Agent prompt files
│   ├── tests/                      # Pytest suite
│   ├── requirements.txt            # Direct dependency ranges
│   └── requirements.lock.txt       # Resolved dependency snapshot
├── frontend/
│   ├── app/                        # Next.js routes and dashboard pages
│   ├── components/                 # Sidebar, landing navigation, footer
│   ├── lib/api.ts                  # Frontend API calls
│   ├── lib/session.ts              # Browser-local guided workflow store
│   ├── lib/supabase*.ts            # Supabase clients
│   ├── proxy.ts                    # Supabase session refresh middleware
│   ├── .env.example                # Placeholder environment variables
│   └── package.json                # Frontend scripts and dependencies
├── CONTEXT.md                      # Additional project-context notes
├── SETUP.md                        # Setup notes; verify against current settings
├── IMPROVEMENTS.md                 # Historical improvement notes; may be stale
└── README.md                       # This project dossier/report source
```

The source files are authoritative when a historical note, stale feature description, or this summary disagrees with current code. In particular, older docs may call the draft a full “paper,” may list a Results section, may identify a previous model, or may incorrectly describe features as complete.

## 12. Suggested structure for a 60–70 page university report

This repository dossier is intended to provide source-grounded context for a separate report. A possible report structure is:

| Chapter | Suggested content | Possible page range* |
|---|---|---:|
| Front matter | Title page, declaration, certificate, acknowledgements, abstract, contents, figures/tables, abbreviations | 5–8 |
| 1. Introduction | Background, problem statement, motivation, objectives, scope, contributions, report organization | 5–7 |
| 2. Literature review | Academic research workflows, scholarly search, evidence-grounded LLMs, retrieval, research gaps, comparative review | 8–12 |
| 3. Requirements and analysis | Stakeholders, functional/non-functional requirements, use cases, constraints, feasibility, risks | 5–7 |
| 4. System design | Architecture, sequence/data-flow diagrams, database schema, API design, authentication boundaries, UI navigation | 8–10 |
| 5. Implementation | Frontend, backend, literature aggregation, LLM provider, RAG/evidence, proposal generator, originality review | 10–13 |
| 6. Testing and evaluation | Test strategy/results, environment, datasets, methodology, measured results, error analysis, limitations | 8–12 |
| 7. Conclusion and future work | Achievements, limitations, planned research, security, scale, product validation, possible business exploration | 3–5 |
| References and appendices | Source citations, API examples, schemas, test records, selected screenshots, setup guide | 6–10 |

*Page allocation is guidance only; the university template and supervisor's instructions take priority. Do not increase page count with repeated prose or unsupported claims. Diagrams and evaluation tables should be based on the implementation and measured evidence.

## 13. Instructions for an AI assistant preparing the report

Use this Markdown file as the project context when preparing the report:

1. Treat the current repository source code as the implementation authority; this dossier summarizes it and may become stale after code changes.
2. Distinguish the dashboard workflow from the experimental autonomous backend. Do not imply the latter is a fully integrated, production-ready product.
3. Describe the generated document as a **research proposal draft** with an **Evaluation Plan**. Do not claim the system produced or validated empirical Results.
4. Never invent student/university details, screenshots, datasets, sample sizes, expert opinions, test outputs, comparison scores, citations, measured performance, cost, or revenue. Use clearly marked placeholders or ask the student for evidence.
5. Explain the retrieval representation precisely: TF-IDF plus SVD and BM25, not a pretrained neural embedding model.
6. Explain that exact shared-word matching is not semantic novelty detection.
7. Include real limitations, especially LLM correctness, abstract/full-text coverage, browser-local state, in-memory history, backend authorization, and autonomous experiment execution.
8. Use citations for external academic claims and compare systems only using verifiable published sources, not invented competitor capabilities.
9. Keep the report understandable to an undergraduate examiner: define technical terms, show actual architecture and data flow, and link each objective to implementation and tests.
10. Request actual run logs, screenshots, environment details, university formatting rules, and any human-evaluation data from the student before writing evidence-dependent sections.

## 14. Glossary

| Term | Meaning in this project |
|---|---|
| API | Application Programming Interface; endpoints used by the frontend and other clients |
| arXiv | Open-access repository and API used for scholarly preprint discovery |
| BM25 | Lexical information-retrieval ranking method used by the project chunk retriever |
| CORS | Browser policy controlling which web origins may call an API; not an authentication mechanism |
| Evidence item | A candidate claim linked to source text, metadata, and a paper/chunk |
| FastAPI | Python web framework used to implement backend APIs |
| Gap | A candidate unresolved research question/limitation suggested from supplied literature |
| Groq | External inference service used by the configurable language-model provider |
| IEEEtran | LaTeX class commonly used for IEEE-style conference/journal document layouts |
| LLM | Large language model; generates language or structured research assistance |
| Local storage | Browser key-value storage scoped to a browser profile/origin |
| LangGraph | Graph-based orchestration framework used by the experimental backend workflow |
| Pydantic | Python data validation and schema library |
| RAG | Retrieval-Augmented Generation; a family of techniques that supply retrieved material to generation |
| SVD | Singular Value Decomposition; used here to reduce TF-IDF features into a smaller vector representation |
| Supabase | Hosted authentication/backend platform used for frontend identity and session handling |
| TF-IDF | Term Frequency–Inverse Document Frequency, a statistical text representation |

## 15. Source references and maintenance

Key implementation files to inspect when updating this dossier:

- Backend startup/configuration: `researchai/backend/main.py`, `config.py`, `database.py`.
- Guided workflow: `researchai/backend/routers/papers.py`, `gaps.py`, `problems.py`, `draft.py`, `tutor.py`, `publish.py`, `history.py`.
- Experimental workflow: `researchai/backend/routers/projects.py`, `literature.py`, `autonomous.py`; `researchai/backend/agents/`.
- Retrieval and evidence: `researchai/backend/services/literature/`, `researchai/backend/services/rag/`, `researchai/backend/services/llm.py`.
- Data model and contracts: `researchai/backend/models/entities.py`, `researchai/backend/schemas/research.py`.
- Tests: `researchai/backend/tests/`.
- UI: `researchai/frontend/app/dashboard/`, `researchai/frontend/app/page.tsx`, `researchai/frontend/lib/`, `researchai/frontend/app/api/proxy/[...path]/route.ts`.

**Maintenance rule:** this Markdown file is the project's report-source dossier. Re-check model defaults, setup commands, endpoint routes, tests, and security notes against code before using it for an assessed submission.
