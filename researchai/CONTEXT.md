# ResearchAI — Full Project Context

> This document is written for an AI assistant (LLM) that is new to this codebase.
> Read it fully before making any changes. Every claim here is derived directly from the source code.

---

## 1. What This Project Does

ResearchAI is a **full-stack AI-powered academic research companion**.
It guides a student or researcher through a complete 4-step workflow:

```
Step 1: Paper Finder       → Search arXiv for relevant papers
Step 2: Gap Identifier     → Analyse selected papers to find research gaps
Step 3: Problem Generator  → Turn gaps into research problem statements
Step 4: Draft Generator    → Generate a full 7-section IEEE paper draft
```

Additional standalone tools:
- **AI Tutor** — conversational research guidance
- **Citation Manager** — APA / IEEE / MLA / BibTeX formatting
- **Session History** — view past workflow steps

The output of each pipeline step flows into the next automatically via a shared session store (browser `localStorage`).

---

## 2. Repository Structure

```
researchai/
├── backend/                        # Python FastAPI backend
│   ├── main.py                     # App entry point, router registration, CORS
│   ├── db.py                       # In-memory history store (no DB required)
│   ├── .env                        # GROQ_API_KEY (do NOT commit)
│   └── routers/
│       ├── papers.py               # GET  /papers/search
│       ├── gaps.py                 # POST /gaps/analyze
│       ├── problems.py             # POST /problems/generate
│       ├── draft.py                # POST /draft/generate, /draft/tex, /draft/pdf
│       ├── tutor.py                # POST /tutor/chat
│       ├── publish.py              # POST /publish/cite
│       ├── history.py              # GET  /history
│       └── __init__.py
│
└── frontend/                       # Next.js 16 frontend
    ├── app/
    │   ├── layout.tsx              # Root layout — Inter font, metadata
    │   ├── globals.css             # Design system (dark + light CSS tokens)
    │   ├── page.tsx                # Landing page (light theme marketing site)
    │   ├── login/page.tsx          # Login/signup page (Supabase auth)
    │   ├── terms/page.tsx          # Terms of Service
    │   ├── privacy/page.tsx        # Privacy Policy
    │   ├── auth/callback/route.ts  # Supabase OAuth callback handler
    │   ├── api/proxy/[...path]/
    │   │   └── route.ts            # Auth-gated proxy to FastAPI backend
    │   └── dashboard/
    │       ├── layout.tsx          # Server component — auth guard + sidebar
    │       ├── page.tsx            # Redirects to /dashboard/finder
    │       ├── finder/page.tsx     # Step 1: Paper search UI
    │       ├── gaps/page.tsx       # Step 2: Gap analysis UI
    │       ├── problems/page.tsx   # Step 3: Problem generator UI
    │       ├── draft/page.tsx      # Step 4: Draft generator UI
    │       ├── tutor/page.tsx      # AI Tutor chat UI
    │       ├── publish/page.tsx    # Citation generator + checklist UI
    │       └── history/page.tsx    # Session history UI
    ├── components/
    │   ├── Sidebar.tsx             # Dashboard navigation sidebar
    │   ├── Nav.tsx                 # Landing page fixed navbar
    │   └── Footer.tsx              # Landing page footer
    ├── lib/
    │   ├── api.ts                  # All frontend→backend API calls
    │   ├── session.ts              # localStorage pipeline state manager
    │   ├── supabase.ts             # Supabase client (browser)
    │   └── supabase-server.ts      # Supabase client (server-side SSR)
    ├── .env                        # NEXT_PUBLIC_SUPABASE_URL, NEXT_PUBLIC_SUPABASE_ANON_KEY, NEXT_PUBLIC_API_URL
    └── next.config.ts              # Turbopack config + allowedDevOrigins
```

---

## 3. Technology Stack

### Backend
| Technology | Version | Role |
|---|---|---|
| Python | 3.14.x | Runtime |
| FastAPI | 0.135.x | HTTP framework, routing, Pydantic validation |
| Uvicorn | 0.41.x | ASGI server (`--reload` in dev) |
| Groq SDK | 1.0.0 | LLM API client |
| httpx | 0.28.x | Async HTTP client (arXiv requests) |
| python-dotenv | 1.1.0 | Loads `.env` into `os.environ` |

### Frontend
| Technology | Version | Role |
|---|---|---|
| Next.js | 16.2.2 | React framework, App Router, server components |
| React | 19.x | UI library |
| TypeScript | 5.x | Type safety |
| Tailwind CSS | 4.x | Utility CSS (used minimally — most styles are inline) |
| `@supabase/ssr` | 0.10.x | Supabase SSR auth helpers |
| `@supabase/supabase-js` | 2.x | Supabase JS client |

### External Services
| Service | Used For | Where |
|---|---|---|
| **arXiv Atom API** | Paper search — `https://export.arxiv.org/api/query` | `backend/routers/papers.py` |
| **Groq API** | LLM inference (gap analysis, problem generation, paper drafting, tutor) | `gaps.py`, `problems.py`, `draft.py`, `tutor.py` |
| **Supabase** | Authentication (email+password, Google OAuth, GitHub OAuth) + session cookies | `frontend/lib/supabase*.ts`, `app/login/`, `app/auth/callback/` |

### LLM Model
The backend defaults to:
```
GROQ_MODEL = "openai/gpt-oss-20b"
DEFAULT_LLM_MODEL = "openai/gpt-oss-20b"
```
The shared LLM service redirects legacy model-family settings to `openai/gpt-oss-20b` before sending a request. Empty completions from `openai/gpt-oss-120b` are treated as failures and advance to the next fallback.

The fallback chain tries `openai/gpt-oss-120b` and Gemini when configured.

To list all models available on the account:
```python
from groq import Groq
client = Groq(api_key="...")
for m in client.models.list().data: print(m.id)
```

---

## 4. Authentication Architecture

```
Browser → /login → supabase.auth.signInWithOAuth / signInWithPassword
       → Google/GitHub redirects to /auth/callback?code=...
       → app/auth/callback/route.ts exchanges code for session
       → Sets Supabase session cookies on the response
       → Redirects to /dashboard/finder

Every /dashboard/* page:
  - app/dashboard/layout.tsx (Server Component)
  - Calls createSupabaseServerClient() → supabase.auth.getUser()
  - If no user → redirect("/login")
  - If user → renders <Sidebar user={user}> + {children}

Every API call from the browser:
  - Goes to /api/proxy/[...path] (Next.js route)
  - proxy/route.ts validates Supabase session server-side
  - If no session → 401 JSON
  - If valid → forwards to FastAPI at API_URL with X-User-Id header
```

**OAuth account picker is forced on every sign-in:**
- Google: `queryParams: { prompt: "select_account" }` — always shows account chooser
- GitHub: `queryParams: { login: "" }` — forces GitHub sign-in screen

---

## 5. Backend API — All Endpoints

### `GET /`
Health check. Returns `{"status": "ok"}`.

---

### `GET /papers/search`
Queries arXiv and returns paper metadata.

**Query params:**
- `query` (required) — search string
- `max` (default 10) — number of results (up to 30)

**Returns:**
```json
{
  "papers": [
    {
      "id": "2312.01234v1",
      "title": "...",
      "abstract": "...",
      "authors": ["Name A", "Name B"],
      "year": "2024",
      "url": "https://arxiv.org/abs/2312.01234v1"
    }
  ]
}
```

---

### `POST /gaps/analyze`
Analyses paper abstracts to find research gaps and topic clusters.

**Request body:**
```json
{
  "paper_ids": ["2312.01234v1"],
  "topic": "federated learning",
  "abstracts": ["Abstract text..."]
}
```

**Logic:**
1. If `GROQ_API_KEY` is set and abstracts are provided → calls Groq with 2 prompts (gaps + clusters)
2. Fallback (no key or empty abstracts) → TF-IDF scoring over abstracts for gaps, word-frequency clustering

**Returns:**
```json
{
  "gaps": ["Gap sentence 1", "Gap sentence 2"],
  "clusters": [["word1", "word2"], ["word3", "word4"]]
}
```

---

### `POST /problems/generate`
Converts research gaps into problem statements.

**Request body:**
```json
{
  "gaps": ["Gap sentence 1"],
  "topic": "federated learning"
}
```

**Logic:**
1. If `GROQ_API_KEY` → Groq generates 4–5 problem statement paragraphs
2. Fallback → template-based statements using gap text

**Returns:**
```json
{ "problems": ["Problem statement paragraph 1", "..."] }
```

---

### `POST /draft/generate`
Generates a 7-section IEEE paper draft.

**Request body:**
```json
{
  "problem_statement": "...",
  "papers": ["Paper title 1", "Paper title 2"],
  "author": "Jane Smith"
}
```

**Logic:**
1. `build_sections_ai()` — fires 7 sequential Groq calls (one per section)
2. Each section falls back to `_fallback_section()` if Groq returns empty
3. `build_latex()` — assembles valid IEEEtran LaTeX source

**Returns:**
```json
{
  "latex": "\\documentclass[conference]{IEEEtran}...",
  "title": "...",
  "author": "...",
  "sections": {
    "Abstract": "...",
    "Introduction": "...",
    "Literature Review": "...",
    "Methodology": "...",
    "Results": "...",
    "Conclusion": "...",
    "Future Work": "..."
  },
  "ai_powered": true
}
```

---

### `POST /draft/tex`
Same as `/draft/generate` but returns the raw `.tex` file as a download (`application/x-tex`).

---

### `POST /draft/pdf`
Same as `/draft/generate` but:
1. If `pdflatex` is on PATH → compiles LaTeX to PDF and returns `application/pdf`
2. If not → falls back to returning the `.tex` file

---

### `POST /tutor/chat`
Conversational AI research tutor.

**Request body:**
```json
{
  "message": "What is a research gap?",
  "history": [
    {"role": "user", "content": "..."},
    {"role": "assistant", "content": "..."}
  ]
}
```

**Logic:**
1. Groq call with last 6 turns of history
2. Fallback → keyword-matched canned responses for: `methodology`, `abstract`, `citation`, `gap`, `hypothesis`, `literature`, `contribution`

**Returns:** `{ "response": "..." }`

---

### `POST /publish/cite`
Formats a citation in a specified style.

**Request body:**
```json
{
  "paper": {
    "title": "...", "authors": "...", "year": "2024",
    "journal": "...", "doi": "10.xxxx/xxxxx"
  },
  "style": "APA"
}
```

**Supported styles:** `APA`, `IEEE`, `MLA`, `BIBTEX` (case-insensitive)

**Returns:** `{ "citation": "Formatted citation string" }`

---

### `GET /history`
Returns session history for the authenticated user.

**Header required:** `X-User-Id` (injected by the proxy automatically)

**Returns:** `{ "history": [...] }`

> Note: History is stored in Python in-memory (`db.py`). It resets on every backend restart. No persistent database is connected.

---

## 6. Frontend Session State

All pipeline state is stored in `localStorage` under the key `researchai_session`.

**Shape (`lib/session.ts`):**
```typescript
interface SessionData {
  topic: string;            // Search query from Paper Finder
  papers: Paper[];          // All search results
  selectedPapers: Paper[];  // Papers selected by user for analysis
  gaps: string[];           // Gap sentences from Gap Identifier
  clusters: string[][];     // Topic clusters from Gap Identifier
  problems: string[];       // Problem statements (first = selected one)
  draft: string;            // JSON.stringify(DraftResult) from Draft Generator
}
```

**Functions:**
- `getSession()` — reads from localStorage (returns empty object if SSR)
- `setSession(partial)` — merges partial update into existing session
- `clearSession()` — removes the key entirely (used on Sign Out and New Session)

---

## 7. Design System

Two themes coexist in `globals.css`:

### Dark theme (`:root`) — Dashboard
```
--bg:       #080c10   (near-black)
--surface:  #0e1318
--text:     #e2eaf3
--teal:     #00d4aa   (primary accent)
--teal-dim: #00d4aa14
```

### Light theme (`[data-theme="light"]`) — Landing page, Login, Terms, Privacy
```
--bg:         #f5f3ef  (warm parchment)
--surface:    #ffffff
--text:       #1a1917  (near-black warm)
--accent:     #0d6e5c  (deep academic teal)
--accent-dim: rgba(13,110,92,0.08)
```

**How theme is applied:**
- Dashboard: `app/dashboard/layout.tsx` sets `data-theme="light"` on the wrapper div
- Landing/Login/Terms/Privacy: each page calls `document.body.setAttribute("data-theme", "light")` in a `useEffect` and cleans up on unmount

> `--accent` only exists in `[data-theme="light"]`. Dashboard code never references `--accent` — it uses `--teal`. This is intentional isolation.

---

## 8. Fallback Architecture

Every AI-powered feature has a complete deterministic fallback that activates when `GROQ_API_KEY` is absent or when Groq returns empty content. The app never hard-fails.

| Feature | AI Path | Fallback Path |
|---|---|---|
| Gap analysis | Groq LLM → gap sentences | TF-IDF over abstracts |
| Topic clusters | Groq LLM → cluster keywords | Word-frequency top-40 split into 4 |
| Problem generation | Groq LLM → paragraphs | Template sentences from gap text |
| Draft — each of 7 sections | Groq LLM → section text | Hard-coded template paragraph per section |
| Tutor | Groq LLM → response | Keyword-matched dict (7 keywords) |
| PDF download | pdflatex compile | Returns .tex file instead |
| Proxy non-JSON response | — | Wraps in `{"error": text}` JSON |
| Auth error in OAuth | — | Redirects to `/login?error=...` |
| Dashboard no session | — | Server redirect to `/login` |

---

## 9. How to Run

### Prerequisites
- Python 3.11+ with pip
- Node.js 18+ with npm
- A Groq API key (free at https://console.groq.com/keys)
- A Supabase project with Google and GitHub OAuth configured

### Backend
```bash
cd researchai/backend
# Install dependencies
pip install fastapi uvicorn groq httpx python-dotenv

# Set environment variable
# Edit .env and set: GROQ_API_KEY="gsk_..."

# Start server
python -m uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```
Backend runs at `http://localhost:8000`

### Frontend
```bash
cd researchai/frontend
# Install dependencies
npm install

# Set environment variables
# Edit .env:
# NEXT_PUBLIC_SUPABASE_URL="https://your-project.supabase.co"
# NEXT_PUBLIC_SUPABASE_ANON_KEY="eyJ..."
# NEXT_PUBLIC_API_URL=http://localhost:8000

# Start dev server
npm run dev
```
Frontend runs at `http://localhost:3000`

### Open two terminals — one for backend, one for frontend. Both must be running simultaneously.

---

## 10. Key Constraints and Known Issues

### LLM model returns empty content
The backend uses `openai/gpt-oss-20b` by default. Empty responses from alternate Groq models are rejected and proceed to another configured fallback instead of being treated as successful output.

### Session history is not persistent
`db.py` uses a Python list in memory. Restarting the backend clears all history. No database is connected.

### PDF compilation requires pdflatex
`/draft/pdf` only produces a PDF if `pdflatex` is installed and on PATH. Otherwise it silently returns a `.tex` file. This is intentional and handled gracefully.

### arXiv rate limiting
No rate limiting is implemented on the backend. Heavy use may trigger arXiv's own throttling.

### Supabase project must be active
If the Supabase project is paused (free tier auto-pauses after inactivity), all auth calls fail with `ENOTFOUND`. Resume the project at https://supabase.com/dashboard before running.

---

## 11. File-by-File Quick Reference

| File | What it does | Touch if you want to… |
|---|---|---|
| `backend/main.py` | Registers all routers, sets CORS to `*` | Add a new router |
| `backend/db.py` | In-memory history store | Add persistent DB |
| `backend/routers/papers.py` | arXiv search, XML parse | Change search params or add filters |
| `backend/routers/gaps.py` | TF-IDF fallback + Groq gap analysis | Change LLM prompts for gap analysis |
| `backend/routers/problems.py` | Groq problem statement generation | Change number/style of problems |
| `backend/routers/draft.py` | 7-section paper generation, LaTeX build, PDF compile | Change paper sections, LaTeX template, citation style |
| `backend/routers/tutor.py` | Groq chat with history, keyword fallbacks | Add more fallback keywords or change system prompt |
| `backend/routers/publish.py` | Pure string formatting for 4 citation styles | Add a new citation style (e.g. Chicago) |
| `backend/routers/history.py` | Returns history for X-User-Id | Connect to a real database |
| `frontend/lib/api.ts` | All frontend→backend fetch calls | Add a new API endpoint call |
| `frontend/lib/session.ts` | localStorage session read/write/clear | Add a new field to the pipeline state |
| `frontend/app/api/proxy/[...path]/route.ts` | Auth guard + request proxy to FastAPI | Change how auth header is forwarded |
| `frontend/app/auth/callback/route.ts` | Exchanges OAuth code for Supabase session | Debug OAuth redirect issues |
| `frontend/app/globals.css` | All CSS tokens + utility classes for both themes | Change colors, typography, spacing |
| `frontend/components/Sidebar.tsx` | Dashboard navigation, pipeline progress, sign out | Add/remove nav items |

---

## 12. What Has NOT Been Implemented

These features do not exist in the current codebase. Do not assume they are present:

- No persistent database (Supabase DB, Postgres, etc.) — history is in-memory only
- No file uploads — users cannot upload their own PDFs
- No vector search / embeddings / RAG — paper retrieval is pure arXiv keyword search
- No user profiles or settings pages
- No email notifications
- No rate limiting on the backend
- No analytics or logging beyond what FastAPI prints to stdout
- No tests (unit, integration, or e2e)
- No CI/CD pipeline
- No production deployment configuration

---

*Last updated: September 2026. Generated from direct codebase inspection.*
