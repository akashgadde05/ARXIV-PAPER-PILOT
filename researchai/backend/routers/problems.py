import asyncio
import json
import math
import re
import threading
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Header, HTTPException
from groq import APIError, RateLimitError
from pydantic import BaseModel, Field

from config import settings
from services.llm import (
    EmptyCompletionError,
    LLMQuotaExceededError,
    LLMUnavailableError,
    has_configured_llm_provider,
    provider_retry_after_seconds,
    groq_chat_completion_with_fallback,
)
from services.llm_errors import LLMError

router = APIRouter()

PROMPT_PATH = Path(__file__).parent.parent / "prompts" / "problem_generator.md"
PROBLEM_SYSTEM_PROMPT = PROMPT_PATH.read_text(encoding="utf-8")
GROQ_API_KEY = settings.GROQ_API_KEY or ""
GROQ_MODEL = (
    settings.PROBLEM_GENERATION_MODEL
    or settings.GROQ_PRIMARY_MODEL
    or settings.GROQ_MODEL
)
MAX_GAPS = 8
MAX_CONCURRENT_GENERATIONS = 2
MAX_ABSTRACT_CONTEXT_CHARS = 700
MAX_SUPPORTING_EVIDENCE_CHARS = 500
PARAGRAPH_MIN_WORDS = 80
PARAGRAPH_MAX_WORDS = 190
MAX_GENERATION_ATTEMPTS = 4


class ProblemsRequest(BaseModel):
    gaps: list[str] = Field(min_length=1, max_length=MAX_GAPS)
    topic: str = Field(min_length=2, max_length=300)
    papers: list[dict[str, Any]] = Field(default_factory=list)


class GeneratedProblem(BaseModel):
    title: str = Field(min_length=8, max_length=180)
    paragraph: str = Field(min_length=1)
    research_objective: str = Field(min_length=12, max_length=400)

    model_config = {"str_strip_whitespace": True}


class ProblemStatement(BaseModel):
    gap_number: int = Field(ge=1)
    title: str
    paragraph: str
    research_objective: str


class ProblemGenerationError(Exception):
    pass


CITATION_PATTERN = re.compile(
    r"\[\s*\d+(?:\s*[,;-]\s*\d+)*\s*\]"
    r"|\([A-Z][A-Za-z'-]*(?:\s+et\s+al\.)?,?\s+(?:19|20)\d{2}[a-z]?\)"
    r"|\b[A-Z][A-Za-z'-]+\s+et\s+al\.\s*\(\d{4}\)",
    re.IGNORECASE,
)

FILLER_PHRASES = (
    "critically understudied",
    "the supplied abstract for",
    "despite recent advances",
    "lacks a unified framework",
    "existing approaches fail to adequately address",
    "novel approach",
)

UNSUPPORTED_GENERALIZATIONS = (
    ("real-world context", re.compile(r"\breal[- ]world\b", re.IGNORECASE)),
    (
        "literature-wide claim",
        re.compile(
            r"\b(?:current|existing|prior|previous)\s+"
            r"(?:literature|studies|research|work|methods|approaches)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "frequency claim",
        re.compile(r"\b(?:often|typically|commonly|predominantly|primarily)\b", re.IGNORECASE),
    ),
    (
        "unsupported empirical result",
        re.compile(
            r"\b(?:outperforms?|statistically significant|demonstrated|proven)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "unsupported limitation severity",
        re.compile(
            r"\b(?:fundamental|major|significant)\s+(?:limitation|constraint|challenge|problem)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "unsupported architecture assumption",
        re.compile(
            r"\b(?:(?:traditionally|historically|conventionally)\s+\w+|"
            r"optim[ie]zed\s+for|(?:current|existing)\s+(?:architectures?|designs?))\b",
            re.IGNORECASE,
        ),
    ),
    (
        "unsupported generalization claim",
        re.compile(r"\bgeneralizability\b|\bgeneralisation\b|\bgeneralization\b", re.IGNORECASE),
    ),
    (
        "unsupported negative impact",
        re.compile(r"\bnegative impact\b|\b(?:models?|methods?)\s+capture\b", re.IGNORECASE),
    ),
)

STOP_WORDS = {
    "about", "after", "also", "among", "an", "and", "are", "as", "at", "based",
    "be", "been", "before", "between", "both", "by", "can", "could", "data",
    "does", "during", "each", "for", "from", "further", "has", "have", "how",
    "however", "into", "its", "may", "more", "most", "not", "of", "on", "or",
    "other", "our", "paper", "papers", "proposed", "research", "should", "such",
    "than", "that", "the", "their", "these", "this", "those", "through", "to",
    "under", "using", "was", "were", "what", "when", "where", "which", "while",
    "with", "within", "would",
}


def _words(text: str) -> list[str]:
    return re.findall(r"\b[\w'-]+\b", text.lower())


def _technical_terms(text: str) -> set[str]:
    return {
        word for word in _words(text)
        if len(word) > 2 and word not in STOP_WORDS and not word.isdigit()
    }


def _normalized(text: str) -> str:
    return " ".join(_words(text))


def _unverified_acronym_expansion(text: str, source_text: str) -> str | None:
    source_acronyms = set(re.findall(r"\b([A-Z]{2,})(?:s)?\b", source_text))
    text_words = re.findall(r"\b[\w'-]+\b", text)
    normalized_source = _normalized(source_text)

    for acronym in source_acronyms:
        for start in range(len(text_words) - len(acronym) + 1):
            phrase_words = text_words[start:start + len(acronym)]
            initials = "".join(word[0].upper() for word in phrase_words if word)
            if initials != acronym:
                continue
            phrase = " ".join(phrase_words)
            phrase_pattern = r"\s+".join(re.escape(word) for word in phrase_words)
            acronym_pattern = rf"{re.escape(acronym)}s?"
            explicitly_paired = re.search(
                rf"(?:\b{phrase_pattern}\s*\(\s*{acronym_pattern}\s*\)"
                rf"|\b{acronym_pattern}\s*\(\s*{phrase_pattern}\s*\))",
                text,
                flags=re.IGNORECASE,
            )
            title_case = all(word[0].isupper() for word in phrase_words if word)
            if not explicitly_paired and (
                not title_case
                or any(word.casefold() in STOP_WORDS for word in phrase_words)
            ):
                continue
            if _normalized(phrase) not in normalized_source:
                return phrase
    return None


def _paper_is_cited(gap: str, paper: dict[str, Any]) -> bool:
    normalized_gap = _normalized(gap)
    title = str(paper.get("title") or "").strip()
    paper_id = str(paper.get("id") or "").strip()

    if title and _normalized(title) in normalized_gap:
        return True
    if paper_id and re.search(rf"(?<![\w]){re.escape(paper_id.casefold())}(?![\w])", gap.casefold()):
        return True
    return False


def _extract_supporting_evidence(gap: str, papers: list[dict[str, Any]]) -> str:
    gap_terms = _technical_terms(gap)
    candidates: list[tuple[int, float, str]] = []
    for paper in papers:
        abstract = str(paper.get("abstract") or "").strip()
        sentences = re.split(r"(?<=[.!?])\s+", abstract)
        for sentence in sentences:
            sentence = sentence.strip()
            sentence_terms = _technical_terms(sentence)
            overlap = len(gap_terms & sentence_terms)
            if overlap >= 2:
                candidates.append(
                    (overlap, overlap / max(len(sentence_terms), 1), sentence)
                )

    if not candidates:
        return gap.strip()

    candidates.sort(key=lambda candidate: (candidate[0], candidate[1]), reverse=True)
    return " ".join(candidate[2] for candidate in candidates[:2])


def build_gap_context(gap: str, topic: str, papers: list[dict[str, Any]]) -> dict[str, str]:
    cited_papers = [paper for paper in papers if _paper_is_cited(gap, paper)]
    titles = [
        str(paper.get("title") or paper.get("id") or "").strip()
        for paper in cited_papers
    ]
    abstracts = [
        str(paper.get("abstract") or "").strip()
        for paper in cited_papers
        if str(paper.get("abstract") or "").strip()
    ]

    abstract_context = "\n\n".join(abstracts)[:MAX_ABSTRACT_CONTEXT_CHARS]
    supporting_evidence = _extract_supporting_evidence(gap, cited_papers)
    return {
        "research_domain": topic.strip(),
        "paper_title": "; ".join(title for title in titles if title),
        "research_gap": gap.strip(),
        "supporting_evidence": supporting_evidence[:MAX_SUPPORTING_EVIDENCE_CHARS],
        "abstract": abstract_context,
    }


def _validate_problem(
    problem: GeneratedProblem,
    context: dict[str, str],
) -> None:
    errors: list[str] = []
    source_text = " ".join(context.values())

    for citation in CITATION_PATTERN.findall(problem.paragraph):
        if citation.casefold() not in source_text.casefold():
            errors.append(f"the paragraph contains an unsupported citation ('{citation}')")

    acronym_expansion = _unverified_acronym_expansion(problem.paragraph, source_text)
    if acronym_expansion:
        errors.append(
            f"the paragraph expands an acronym into unsupported wording ('{acronym_expansion}'); "
            "preserve the acronym as it appears in the supplied evidence"
        )

    domain_terms = _technical_terms(context["research_domain"])
    gap_evidence_terms = _technical_terms(
        " ".join(
            (
                context["research_gap"],
                context["supporting_evidence"],
                context["abstract"],
            )
        )
    ) - domain_terms
    for label, pattern in UNSUPPORTED_GENERALIZATIONS:
        match = pattern.search(problem.paragraph)
        if match and not pattern.search(source_text):
            if label == "frequency claim":
                sentence = next(
                    (
                        sentence
                        for sentence in re.split(r"(?<=[.!?])\s+", problem.paragraph)
                        if match.group(0).casefold() in sentence.casefold()
                    ),
                    "",
                )
                if len(_technical_terms(sentence) & gap_evidence_terms) >= 2:
                    continue
            errors.append(
                f"remove the unsupported phrase '{match.group(0)}' ({label}); describe only the supplied "
                "evidence or frame a new direction as a prospective question"
            )

    # Only flag strong causal assertions; hedged verbs (may/might/could) preceding
    # or following the verb within the same clause are acceptable.
    causal_pattern = re.compile(
        r"\b(?:limits?|constrains?|reduces?|degrades?|impairs?|prevents?|"
        r"degradation|causes?|results in|lead to|leads to)\b",
        re.IGNORECASE,
    )
    hedge_pattern = re.compile(
        r"\b(?:may|might|could|potentially|possibly|whether|unclear|unknown|"
        r"hypothesize|suggest|indicate|appear|seem)\b",
        re.IGNORECASE,
    )
    for match in causal_pattern.finditer(problem.paragraph):
        if match.group(0).casefold() in source_text.casefold():
            continue
        # Check a wider window (100 chars before + 60 chars after the verb)
        window_start = max(0, match.start() - 100)
        window_end = min(len(problem.paragraph), match.end() + 60)
        window = problem.paragraph[window_start:window_end]
        if hedge_pattern.search(window):
            continue
        errors.append(
            f"remove the unsupported causal claim '{match.group(0)}'. The evidence leaves this question open; "
            "do not state a consequence as fact. Rewrite it as 'whether this may ...' or remove the claim."
        )

    title_terms = _technical_terms(problem.title)
    gap_terms = _technical_terms(
        " ".join((context["research_gap"], context["supporting_evidence"]))
    )
    paragraph_terms = _technical_terms(problem.paragraph)

    if len(title_terms) < 3:
        errors.append("the title must identify a specific technical research direction")
    elif len(title_terms & (gap_terms | domain_terms)) < 2:
        errors.append("the title is not specific to the supplied gap and research domain")

    source_titles = [
        title.strip()
        for title in context["paper_title"].split(";")
        if title.strip()
    ]
    normalized_title = _normalized(problem.title)
    for source_title in source_titles:
        if normalized_title == _normalized(source_title):
            errors.append("the generated title must not repeat a source paper title")
            break

    paragraph_word_count = len(_words(problem.paragraph))
    if not PARAGRAPH_MIN_WORDS <= paragraph_word_count <= PARAGRAPH_MAX_WORDS:
        adjustment = "Expand" if paragraph_word_count < PARAGRAPH_MIN_WORDS else "Condense"
        errors.append(
            f"the paragraph has {paragraph_word_count} words; rewrite it to contain "
            f"{PARAGRAPH_MIN_WORDS}-{PARAGRAPH_MAX_WORDS} words inclusive, targeting about 150. "
            f"{adjustment} it to six sentences of about 25 words each using only evidence-supported detail."
        )

    output = f"{problem.title}\n{problem.paragraph}\n{problem.research_objective}".casefold()
    filler = next((phrase for phrase in FILLER_PHRASES if phrase in output), None)
    if filler:
        errors.append(f"generic filler phrase is not allowed: {filler}")

    relevance = paragraph_terms & gap_terms
    if len(relevance) < 2:
        errors.append("the statement is not sufficiently grounded in the supplied gap and evidence")
    if domain_terms and not (paragraph_terms | title_terms) & domain_terms:
        errors.append("the statement does not connect to the selected research domain")

    objective_terms = _technical_terms(problem.research_objective)
    if len(objective_terms & (paragraph_terms | title_terms)) < 2:
        errors.append("the research objective is not technically aligned with the statement")

    if errors:
        raise ValueError("; ".join(errors))


def _parse_problem(raw: str) -> GeneratedProblem:
    cleaned = raw.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError as exc:
        raise ValueError("the model response was not valid JSON") from exc
    if not isinstance(data, dict):
        raise ValueError("the model response must be a JSON object")
    return GeneratedProblem.model_validate(data)


def groq_complete(context: dict[str, str], feedback: str = "") -> str:
    if not has_configured_llm_provider(GROQ_API_KEY):
        raise ProblemGenerationError("No valid Groq or Gemini API key is configured.")

    prompt_data = {"input": context}
    if feedback:
        prompt_data["validation_feedback"] = feedback

    response = groq_chat_completion_with_fallback(
        GROQ_API_KEY,
        model=GROQ_MODEL,
        messages=[
            {"role": "system", "content": PROBLEM_SYSTEM_PROMPT},
            {
                "role": "user",
                "content": json.dumps(prompt_data, ensure_ascii=False),
            },
        ],
        max_tokens=settings.LLM_PROBLEM_MAX_OUTPUT_TOKENS,
        temperature=0.25,
    )
    if not response.choices or not response.choices[0].message.content:
        raise ValueError("Groq returned an empty problem statement")
    return response.choices[0].message.content.strip()


def groq_complete_all(
    contexts: list[dict[str, str]],
    gap_ids: list[int] | None = None,
    feedback: dict[int, str] | None = None,
) -> str:
    if not has_configured_llm_provider(GROQ_API_KEY):
        raise ProblemGenerationError("No valid Groq or Gemini API key is configured.")

    selected = [
        (gap_id, context)
        for gap_id, context in enumerate(contexts, start=1)
        if gap_ids is None or gap_id in gap_ids
    ]
    gap_list = "\n".join(
        f"{gap_id}. "
        f"Domain: {context['research_domain'][:300]}; "
        f"Gap: {context['research_gap'][:300]}; "
        f"Evidence: {context['supporting_evidence'][:500]}"
        for gap_id, context in selected
    )
    prompt = (
        "For each numbered research gap below, write one publication-ready research problem. "
        "Return only a JSON object with this shape: "
        '{"problems":[{"gap_id":1,"title":"","statement":"","research_objective":""}]}. '
        "Use only the supplied evidence. Keep each statement to 80-190 words, "
        "with a specific title and a short research objective. "
        "Do not invent empirical results or citations.\n\nGaps:\n"
        + gap_list
    )
    prompt += (
        "\n\nRules: write 100-130 words per statement as open questions. "
        "Use words from the domain and gap in the title and statement, and reuse "
        "them in the objective. No citations. Do not expand acronyms. "
        "Never use: often, typically, commonly, primarily, predominantly, real-world, "
        "generalization, generalizability, existing methods, current research, "
        "outperforms, proven, demonstrated, significant limitation, novel approach, "
        "limits, reduces, degrades, causes, leads to, prevents, constrains, impairs."
    )
    for gap_id, _ in selected:
        if feedback and gap_id in feedback:
            prompt += f"\nFix for gap {gap_id}: {feedback[gap_id][:300]}"
    response = groq_chat_completion_with_fallback(
        GROQ_API_KEY,
        model=GROQ_MODEL,
        messages=[{"role": "user", "content": prompt}],
        max_tokens=min(settings.LLM_PROBLEM_MAX_OUTPUT_TOKENS, 1536),
        temperature=0.25,
        response_format={"type": "json_object"},
    )
    if not response.choices or not response.choices[0].message.content:
        raise ProblemGenerationError("Groq returned an empty batch of problem statements.")
    return response.choices[0].message.content.strip()


def _parse_batch_problems(
    raw: str,
    expected_gap_ids: list[int],
) -> dict[int, GeneratedProblem]:
    cleaned = raw.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    try:
        payload = json.loads(cleaned)
    except json.JSONDecodeError as exc:
        raise ValueError("the batch response was not valid JSON") from exc
    if not isinstance(payload, dict) or not isinstance(payload.get("problems"), list):
        raise ValueError("the batch response must contain a problems array")

    expected = set(expected_gap_ids)
    parsed: dict[int, GeneratedProblem] = {}
    for item in payload["problems"]:
        if not isinstance(item, dict):
            continue
        try:
            gap_id = int(item.get("gap_id"))
        except (TypeError, ValueError):
            continue
        if gap_id not in expected or gap_id in parsed:
            continue
        statement = item.get("statement") or item.get("paragraph")
        objective = item.get("research_objective")
        if not objective and isinstance(item.get("objectives"), list):
            objective = "; ".join(str(value).strip() for value in item["objectives"][:3])
        if not statement or not objective:
            continue
        try:
            parsed[gap_id] = GeneratedProblem(
                title=item.get("title", ""),
                paragraph=statement,
                research_objective=objective,
            )
        except Exception:
            continue
    return parsed


def _build_validated_context(
    gap_number: int,
    gap: str,
    topic: str,
    papers: list[dict[str, Any]],
) -> dict[str, str]:
    if not gap.strip():
        raise ProblemGenerationError(f"Research gap {gap_number} is empty.")
    if any(
        _normalized(gap) == _normalized(str(paper.get("title") or ""))
        for paper in papers
        if str(paper.get("title") or "").strip()
    ):
        raise ProblemGenerationError(
            f"Research gap {gap_number} is only a paper title. "
            "Provide the identified technical gap instead."
        )

    context = build_gap_context(gap, topic, papers)
    if len(_technical_terms(context["research_gap"])) < 3:
        raise ProblemGenerationError(
            f"Research gap {gap_number} is too vague to generate a technical problem. "
            "Provide a specific gap rather than a paper title or topic."
        )
    return context


def _generate_problem_for_gap(
    gap_number: int,
    context: dict[str, str],
    used_titles: set[str],
    title_lock: threading.Lock,
) -> ProblemStatement:
    feedback = ""
    last_error = ""
    for attempt in range(MAX_GENERATION_ATTEMPTS):
        try:
            problem = _parse_problem(groq_complete(context, feedback))
            _validate_problem(problem, context)
            normalized_title = _normalized(problem.title)
            with title_lock:
                if normalized_title in used_titles:
                    raise ValueError("the title duplicates another generated problem")
                used_titles.add(normalized_title)
            return ProblemStatement(
                gap_number=gap_number,
                title=problem.title,
                paragraph=problem.paragraph,
                research_objective=problem.research_objective,
            )
        except ValueError as exc:
            last_error = str(exc)
            feedback = last_error
        except ProblemGenerationError:
            raise
        except EmptyCompletionError as exc:
            raise ProblemGenerationError(
                f"Groq could not produce text for problem statement {gap_number}: {exc}"
            ) from exc
        except (LLMError, RateLimitError, APIError):
            raise
        except Exception as exc:
            last_error = str(exc)
            feedback = f"the previous response was malformed ({last_error}); return only valid JSON"

    raise ProblemGenerationError(
        f"Could not produce a valid problem statement for gap {gap_number}: {last_error}. "
        "Refine the gap or try regenerating."
    )


def generate_problems_ai(
    gaps: list[str],
    topic: str,
    papers: list[dict[str, Any]] | None = None,
) -> list[ProblemStatement]:
    source_papers = papers or []
    contexts = [
        _build_validated_context(gap_number, gap, topic, source_papers)
        for gap_number, gap in enumerate(gaps, start=1)
    ]
    good: dict[int, ProblemStatement] = {}
    feedback: dict[int, str] = {}
    titles: set[str] = set()

    for _round in range(2):
        pending = [i for i in range(1, len(contexts) + 1) if i not in good]
        for start in range(0, len(pending), 3):
            ids = pending[start:start + 3]
            try:
                raw = groq_complete_all(contexts, ids, feedback)
                drafts = _parse_batch_problems(raw, ids)
            except (ValueError, EmptyCompletionError, ProblemGenerationError) as exc:
                feedback.update({i: str(exc) for i in ids})
                continue
            except LLMQuotaExceededError:
                if good:
                    return [good[i] for i in sorted(good)]
                raise

            for gap_id, draft in drafts.items():
                try:
                    _validate_problem(draft, contexts[gap_id - 1])
                    if _normalized(draft.title) in titles:
                        raise ValueError("use a different title")
                except ValueError as exc:
                    feedback[gap_id] = str(exc)
                    continue
                titles.add(_normalized(draft.title))
                good[gap_id] = ProblemStatement(
                    gap_number=gap_id,
                    **draft.model_dump(),
                )

    if not good:
        raise ProblemGenerationError(
            "No problem passed validation: " + "; ".join(feedback.values())
        )
    return [good[i] for i in sorted(good)]


async def generate_problems_concurrently(
    gaps: list[str],
    topic: str,
    papers: list[dict[str, Any]] | None = None,
) -> list[ProblemStatement]:
    return await asyncio.to_thread(generate_problems_ai, gaps, topic, papers)


@router.post("/generate")
async def generate_problems(req: ProblemsRequest, x_user_id: str = Header(default="anonymous")):
    if not has_configured_llm_provider(GROQ_API_KEY):
        raise HTTPException(
            status_code=503,
            detail="Problem generation requires a configured Groq or Gemini API key.",
        )
    if not req.topic.strip() or req.topic.strip().casefold() == "research":
        raise HTTPException(
            status_code=422,
            detail="Provide the selected research domain or topic before generating problems.",
        )

    try:
        problems = await generate_problems_concurrently(req.gaps, req.topic, req.papers)
    except ProblemGenerationError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    except LLMQuotaExceededError as exc:
        retry_after = (
            math.ceil(exc.retry_after_seconds)
            if exc.retry_after_seconds is not None
            else None
        )
        response_headers = {"Retry-After": str(retry_after)} if retry_after else None
        detail = str(exc)
        if retry_after:
            detail = f"{detail} Retry after {retry_after} seconds."
        raise HTTPException(
            status_code=429,
            detail=detail,
            headers=response_headers,
        ) from exc
    except LLMUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except EmptyCompletionError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    except RateLimitError as exc:
        body = exc.body
        error_body = body.get("error") if isinstance(body, dict) else None
        provider_message = (
            error_body.get("message")
            if isinstance(error_body, dict)
            else None
        )
        retry_after = exc.response.headers.get("retry-after")
        if not retry_after:
            retry_after_seconds = provider_retry_after_seconds(exc)
            if retry_after_seconds is not None:
                retry_after = str(max(1, math.ceil(retry_after_seconds)))
        detail = "Groq rate limit reached."
        if isinstance(provider_message, str) and provider_message:
            detail = f"{detail} {provider_message}"
        if retry_after:
            detail = f"{detail} Retry after {retry_after} seconds."
        elif not (isinstance(provider_message, str) and provider_message):
            detail = f"{detail} Wait for the account/model quota to reset, then try again."
        response_headers = {"Retry-After": retry_after} if retry_after else None
        raise HTTPException(
            status_code=429,
            detail=detail,
            headers=response_headers,
        ) from exc
    except APIError as exc:
        status = getattr(exc, "status_code", None)
        raise HTTPException(
            status_code=502,
            detail=f"Groq request failed (HTTP {status or 'unavailable'}). Check the API key, model access, and quota.",
        ) from exc

    return {"problems": [problem.model_dump() for problem in problems]}
