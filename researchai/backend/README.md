# ResearchAI Backend

FastAPI services for the ResearchAI research workflow and experimental autonomous-research pipeline.

## Setup

From `researchai/backend` in PowerShell:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Configure the backend `.env` with the providers you want to use:

```env
GROQ_API_KEY=your_key_here
GROQ_PRIMARY_MODEL=openai/gpt-oss-20b
GROQ_FALLBACK_MODELS=openai/gpt-oss-120b,qwen/qwen3.8-27b
GROQ_MAX_CONCURRENT_REQUESTS=1
GROQ_ENABLE_MODEL_COOLDOWN=true
GROQ_ENABLE_REQUEST_DEDUPLICATION=true
GEMINI_API_KEY=your_key_here
DATABASE_URL=sqlite:///./researchai.db
CORS_ALLOWED_ORIGINS=http://localhost:3000
```

`GROQ_PRIMARY_MODEL` selects the primary model; `GROQ_FALLBACK_MODELS` is an ordered, comma-separated fallback list. If it is unset, the legacy `GROQ_FALLBACK_MODEL` setting is still honored. `GROQ_MODEL` remains a backward-compatible primary alias and defaults to `openai/gpt-oss-20b`. Problem generation uses `PROBLEM_GENERATION_MODEL` when set and otherwise the configured primary model. Task output budgets are configurable with `LLM_PROBLEM_MAX_OUTPUT_TOKENS`, `LLM_GAP_MAX_OUTPUT_TOKENS`, `LLM_LITERATURE_MAX_OUTPUT_TOKENS`, `LLM_METHODOLOGY_MAX_OUTPUT_TOKENS`, and `LLM_REPORT_MAX_OUTPUT_TOKENS`, bounded by `LLM_MAX_OUTPUT_TOKENS`.

The shared provider layer checks Groq and Gemini completions for usable text, retries token-truncated Groq output once at the model's configured output cap, and tries each configured Groq fallback at most once before Gemini when enabled. GPT-OSS requests use hidden reasoning mode; Qwen receives no GPT-OSS-only parameters. Groq request token limits use `max_completion_tokens`. ResearchAI caps Qwen output at 1,536 tokens and lowers that cap when the latest provider-reported token quota, after prompt and reservation estimates, is smaller; if the reported remainder cannot cover the prompt, it skips the provider request and reports the reset delay. [`qwen/qwen3.8-27b`](https://console.groq.com/docs/model/qwen/qwen3.8-27b) is listed in Groq's [current model catalogue](https://console.groq.com/docs/models) as a Preview model, so catalogue presence does not guarantee account access or free-tier quota; model-specific 403/404 and quota responses enter cooldown and cause the next configured fallback to be considered. Its current Groq model page lists a 131,072-token context window, 16,384-token output maximum, JSON Schema/JSON mode, and tool use. The current ResearchAI workflows use Pydantic-validated JSON outputs and do not execute model tool calls.

Requests honor `LLM_TIMEOUT_SECONDS`, use bounded retries for transient server/network failures, and are limited by `GROQ_MAX_CONCURRENT_REQUESTS` (default 1). A 429 is not retried against the same model; the configured fallback is tried instead. Quota reservations are thread-safe within one backend process and reconciled with provider token usage when available. `GROQ_ENABLE_MODEL_COOLDOWN` and `GROQ_ENABLE_REQUEST_DEDUPLICATION` control the corresponding behaviors. Set a real `GEMINI_API_KEY` to enable cross-provider fallback; leave it blank if Gemini is not configured. Never commit `.env` or real API credentials. `GEMINI_MODEL` defaults to `gemini-2.5-flash`; `RESEARCH_LOOP_COOLDOWN_SECONDS` controls the pause before a research revision iteration.

Quota snapshots and prompt-free usage events are stored in the configured database. Provider-reported remaining quota is preferred; optional `LLM_REQUESTS_PER_MINUTE_LIMIT`, `LLM_REQUESTS_PER_DAY_LIMIT`, `LLM_TOKENS_PER_MINUTE_LIMIT`, and `LLM_TOKENS_PER_DAY_LIMIT` provide locally configured limits. `LLM_QUOTA_SAFETY_MARGIN` reserves a fraction of those limits. Leave limits unset unless the account's quotas are known. `GET /llm/status` reports configured provider names, model IDs, and quota snapshots; it never returns API keys. Structured outputs are schema-validated before entering the short-lived in-memory response cache. Identical concurrent provider requests are coalesced in-process.

Start the API with:

```powershell
uvicorn main:app --reload --port 8000
```

## Main API areas

- `GET /papers/search` — search arXiv and return paper metadata and abstracts.
- `POST /gaps/analyze` — analyze supplied papers, attempting PDF text extraction and Groq-assisted evidence analysis; without Groq, the fallback uses abstracts.
- `POST /problems/generate` — generate and validate a separate structured problem statement for each supplied gap.
- `POST /draft/generate`, `/draft/tex`, `/draft/pdf` — create an IEEEtran-formatted **research proposal draft**.
- `POST /projects`, `/literature`, `/autonomous` — project-oriented autonomous research workflow.
- `POST /publish/cite` — format supplied paper metadata as a citation.
- `GET /docs` — interactive API documentation.

The backend registers both the student workflow and the project-oriented autonomous workflow. Treat the latter as an experimental pipeline, not as evidence that the generated research has been conducted.

## Draft integrity

Draft generation produces a proposed methodology and an **Evaluation Plan**, not experimental findings. It must not report invented results. If Groq is unavailable or a generated section contains a detected unsupported empirical claim, the API uses visibly identified proposal scaffolding instead. The `/draft/generate` response includes `generation_mode` (`ai`, `partial`, or `template`) so the client can distinguish full AI output from fallback sections.

The draft endpoint receives selected paper titles, authors, years, URLs, and abstracts from the paper finder. Literature claims may cite only numbered sources with supplied abstracts; citation indexes are checked, but claim-to-source entailment still requires human review. Legacy title-only input is accepted but marked bibliographically incomplete. Verify every reference against the original paper, and report measured results only after running the experiments. Generated text is a draft and is not ready for submission without review.

The generated draft also includes an Originality Stress Test. It reports source/abstract/metadata counts, shows exact terms shared between the problem statement and supplied source text as reading cues, and provides researcher-led comparison and evaluation prompts. These are not semantic similarity results, novelty scores, or a novelty certification. Draft review notes are saved in the user's browser session.

The shared client disables SDK-managed Groq retries. On transient server/network failures it honors provider retry delays when available, within `LLM_MAX_RETRY_DELAY_SECONDS`, before moving to the next configured model. Empty completions are treated as provider failures; token-budget retries are only attempted when Groq reports that the response ended due to its output limit. Provider failures are not retried as malformed problem JSON. These measures can smooth bursts and avoid predictable quota overruns, but cannot increase the quota of the configured provider account.

## Evaluation plan for the project

To evaluate the evidence-grounded Problem Generator as a final-year project:

1. Build a fixed test set of paper groups and independently verified research gaps.
2. Compare the structured per-gap generator with a generic single-prompt baseline using the same inputs and model settings.
3. Have reviewers assess evidence traceability, technical/domain relevance, specificity, and alignment between each problem and its objective. Use blinded output labels where practical.
4. Report unsupported-claim rate, duplicate-gap rate, format validity, latency, and model/API cost. Include reviewer agreement and document the scoring rubric, prompts, model/version, and sampling procedure.
5. Report measured results only after completing the study. This repository does not currently include completed benchmark results or expert ratings.

## Tests

From `researchai/backend`:

```powershell
pytest -q
```

Tests use mocks for LLM and external service interactions; they verify application behavior, not the scientific quality of live model outputs.

## Configuration and deployment

`GROQ_API_KEY` is optional when Gemini is configured; without either provider, endpoints that require generation use their documented fallback or return a provider-configuration error. `GROQ_PRIMARY_MODEL` selects the primary Groq model and `GROQ_FALLBACK_MODELS` sets the ordered list; the legacy single fallback setting remains supported. `DATABASE_URL` configures the SQLAlchemy database. `CORS_ALLOWED_ORIGINS` is a comma-separated allowlist; set it to the exact frontend origin(s) before deployment. The local development default is `http://localhost:3000`.

Authentication and authorization should also be verified for every deployed API route; CORS is not an authentication mechanism.
