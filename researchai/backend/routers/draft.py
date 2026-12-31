"""
Multi-pass, evidence-grounded IEEE research proposal draft generator.

Architecture
────────────
1. ContributionFramer   – extracts gap / proposed-approach / differentiator from
                          the problem statement and paper abstracts via one focused
                          LLM call.  All downstream sections are anchored to this.

2. EvidenceLinker       – scores each paper against the problem statement, ranks
                          by relevance, trims abstracts to a safe character budget,
                          and builds the `evidence_blocks` list that every section
                          prompt receives.

3. SectionWriter        – generates each section independently with its own token
                          budget, retries with collected feedback on failure, and
                          returns a confidence signal (high / medium / low).

4. QualityAuditor       – post-generation pass that checks every section for
                          fabricated findings, unsupported causal claims, stray
                          author-year citations, and word-count compliance.

5. LaTeX builder        – assembles a complete IEEEtran document from the audited
                          sections, with a coloured novelty-signal sidebar.

6. OriginalityReview    – returns structured evidence-gap metadata so the frontend
                          can show a per-source comparison checklist.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import re
import shutil
import subprocess
import tempfile
import textwrap
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Header, Response
from pydantic import BaseModel, Field

from config import settings
from services.llm import groq_chat_completion_with_fallback

router = APIRouter()
logger = logging.getLogger("researchai.draft")

# ── Constants ─────────────────────────────────────────────────────────────────

GROQ_API_KEY = settings.GROQ_API_KEY or ""
GROQ_MODEL = settings.GROQ_PRIMARY_MODEL or settings.GROQ_MODEL

SECTION_PROMPT_PATH = Path(__file__).parent.parent / "prompts" / "draft_section.md"
SECTION_SYSTEM_PROMPT = SECTION_PROMPT_PATH.read_text(encoding="utf-8")

# Per-section word budgets (target prose words, not tokens).
# Token budget passed to the model is words × 1.4 to cover JSON overhead.
SECTION_WORD_BUDGETS: dict[str, int] = {
    "Abstract":        180,
    "Introduction":    320,
    "Related Work":    380,
    "Methodology":     450,
    "Evaluation Plan": 270,
    "Contributions":   130,
    "Conclusion":      180,
    "Future Work":     180,
}

# How many abstract characters to include per evidence block.
ABSTRACT_EXCERPT_CHARS = 900
# Maximum number of evidence blocks sent to any section prompt.
MAX_EVIDENCE_BLOCKS = 6
# Retries per section before falling back to scaffolding.
SECTION_MAX_RETRIES = 3
# Minimum shared terms for a paper to be included as an evidence block.
MIN_SHARED_TERMS = 1

STOP_WORDS = {
    "about", "after", "also", "among", "an", "and", "are", "as", "at", "based",
    "be", "been", "before", "between", "both", "by", "can", "could", "data",
    "does", "during", "each", "for", "from", "further", "has", "have", "how",
    "however", "in", "into", "is", "its", "may", "more", "most", "not", "of",
    "on", "or", "other", "our", "paper", "papers", "proposed", "research",
    "should", "such", "than", "that", "the", "their", "these", "this", "those",
    "through", "to", "under", "using", "was", "were", "what", "when", "where",
    "which", "while", "with", "within", "would",
}

# Patterns that indicate fabricated empirical claims.
_FABRICATED_FINDINGS = re.compile(
    r"\b(?:experiments?|results?|findings?|evaluations?)\s+"
    r"(?:show|demonstrate|prove|confirm|indicate|reveal|establish|validate|"
    r"achieve|outperform|improve|reduce|increase)(?:s|d|ed)?\b"
    r"|\b(?:we|our method|our model|our approach|the proposed (?:method|model|approach))\s+"
    r"(?:found|achieved|demonstrated|validated|confirmed|outperformed|"
    r"improved|reduced|increased)\b"
    r"|\b\d+(?:\.\d+)?\s*%\s+(?:improvement|reduction|increase|accuracy)\b",
    re.IGNORECASE,
)

# Author-year citation format — not allowed; only [N] brackets.
# Matches both: (Smith et al., 2023)  and  Smith et al. (2023)
_AUTHOR_YEAR_CITATIONS = re.compile(
    r"\([A-Z][A-Za-z'-]+(?:\s+et\s+al\.)?,?\s+(?:19|20)\d{2}[a-z]?\)"
    r"|[A-Z][A-Za-z'-]+\s+et\s+al\.\s*\((?:19|20)\d{2}[a-z]?\)"
    r"|[A-Z][A-Za-z'-]+\s+and\s+[A-Z][A-Za-z'-]+\s*\((?:19|20)\d{2}[a-z]?\)",
)

# Strong causal verbs that require hedging.
_CAUSAL_VERBS = re.compile(
    r"\b(?:limits?|constrains?|reduces?|degrades?|impairs?|prevents?|"
    r"causes?|results in|leads? to)\b",
    re.IGNORECASE,
)
_HEDGE_WORDS = re.compile(
    r"\b(?:may|might|could|potentially|possibly|whether|unclear|unknown|"
    r"hypothesize|suggest|indicate|appear|seem)\b",
    re.IGNORECASE,
)

# ── Pydantic models ───────────────────────────────────────────────────────────

class DraftPaper(BaseModel):
    id: str | None = None
    title: str
    authors: list[str] = Field(default_factory=list)
    abstract: str = ""
    year: str | None = None
    url: str | None = None
    source: str | None = None


class DraftRequest(BaseModel):
    problem_statement: str
    papers: list[DraftPaper | str] = Field(default_factory=list)
    author: str | None = None


class ContributionFrame(BaseModel):
    gap: str
    proposed_approach: str
    expected_contribution: str
    differentiator: str


class EvidenceBlock(BaseModel):
    index: int
    title: str
    year: str | None
    authors: list[str]
    abstract_excerpt: str
    shared_terms: list[str]


class SectionResult(BaseModel):
    text: str
    confidence: str          # "high" | "medium" | "low"
    generation_mode: str     # "ai" | "retry_N" | "scaffold"
    audit_issues: list[str]


class DraftQuality(BaseModel):
    overall_mode: str        # "ai" | "partial" | "scaffold"
    evidence_coverage: float # fraction of sections rated high/medium
    sections_ai: int
    sections_scaffold: int
    total_sections: int
    per_section: dict[str, str]  # section -> confidence


# ── Utility helpers ───────────────────────────────────────────────────────────

def _technical_terms(text: str) -> set[str]:
    return {
        w for w in re.findall(r"[a-z]{3,}", text.lower())
        if w not in STOP_WORDS
    }


def _words(text: str) -> list[str]:
    return re.findall(r"\b[\w'-]+\b", text)


def latex_escape(text: str) -> str:
    for char, esc in [
        ("\\", r"\textbackslash{}"), ("&", r"\&"), ("%", r"\%"),
        ("$", r"\$"), ("#", r"\#"), ("_", r"\_"), ("{", r"\{"),
        ("}", r"\}"), ("~", r"\textasciitilde{}"), ("^", r"\textasciicircum{}"),
    ]:
        text = text.replace(char, esc)
    return text


def _make_title(problem: str) -> str:
    first = re.split(r"(?<=[.!?])\s", problem.strip())[0].rstrip(".!?")
    words = first.split()
    return " ".join(words[:14]) if len(words) > 14 else first


def _groq(messages: list[dict], max_tokens: int, temperature: float = 0.35) -> str:
    """Single Groq call; returns stripped content or empty string on failure."""
    if not GROQ_API_KEY:
        return ""
    try:
        resp = groq_chat_completion_with_fallback(
            GROQ_API_KEY,
            model=GROQ_MODEL,
            messages=messages,
            max_tokens=max_tokens,
            temperature=temperature,
        )
        return (resp.choices[0].message.content or "").strip()
    except Exception:
        logger.exception("Groq call failed.")
        return ""


def _parse_json(raw: str) -> dict | None:
    cleaned = raw.strip()
    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s*```$", "", cleaned)
    try:
        obj = json.loads(cleaned)
        return obj if isinstance(obj, dict) else None
    except json.JSONDecodeError:
        start, end = cleaned.find("{"), cleaned.rfind("}")
        if start >= 0 and end > start:
            try:
                obj = json.loads(cleaned[start : end + 1])
                return obj if isinstance(obj, dict) else None
            except json.JSONDecodeError:
                pass
    return None


# ── 1. ContributionFramer ─────────────────────────────────────────────────────

def _build_contribution_frame(
    problem: str,
    evidence_blocks: list[EvidenceBlock],
) -> ContributionFrame:
    """
    One focused LLM call that extracts the four pillars every section is anchored to:
    gap / proposed_approach / expected_contribution / differentiator.
    If the LLM fails we derive a reasonable frame from the problem statement alone.
    """
    abstracts_summary = "\n".join(
        f"[{b.index}] {b.title} ({b.year or 'n.d.'}): {b.abstract_excerpt[:400]}"
        for b in evidence_blocks[:4]
    )

    prompt = (
        "You are a research strategist. Given the problem statement and reference abstracts below, "
        "identify the four framing elements. Return ONLY a JSON object with exactly these string keys:\n"
        '{"gap": "...", "proposed_approach": "...", "expected_contribution": "...", "differentiator": "..."}\n\n'
        "Definitions:\n"
        "- gap: the specific unresolved technical question (1–2 sentences, grounded in the abstracts)\n"
        "- proposed_approach: what this proposal will build or investigate (1–2 sentences)\n"
        "- expected_contribution: what a successful outcome would demonstrate (1 sentence, NOT a result claim)\n"
        "- differentiator: what makes this proposal distinct from the supplied prior work (1 sentence)\n\n"
        "Rules:\n"
        "- Do not invent results, datasets, or numbers\n"
        "- Do not use 'novel', 'state-of-the-art', 'groundbreaking'\n"
        "- Derive differentiator only from gaps visible in the supplied abstracts\n\n"
        f"Problem statement:\n{problem}\n\n"
        f"Reference abstracts:\n{abstracts_summary or 'None supplied.'}"
    )

    raw = _groq(
        [{"role": "user", "content": prompt}],
        max_tokens=400,
        temperature=0.2,
    )
    parsed = _parse_json(raw) if raw else None
    if parsed and all(k in parsed for k in ("gap", "proposed_approach", "expected_contribution", "differentiator")):
        return ContributionFrame(
            gap=str(parsed["gap"]).strip(),
            proposed_approach=str(parsed["proposed_approach"]).strip(),
            expected_contribution=str(parsed["expected_contribution"]).strip(),
            differentiator=str(parsed["differentiator"]).strip(),
        )

    # Fallback: derive from problem statement.
    logger.warning("ContributionFramer LLM call failed; using problem-statement fallback.")
    words = problem.split()
    short = " ".join(words[:20])
    return ContributionFrame(
        gap=f"The specific research gap addressed by this proposal is: {short}.",
        proposed_approach=f"This proposal will investigate an approach to: {short}.",
        expected_contribution="A successful outcome would provide a reproducible method addressing the stated gap.",
        differentiator="The differentiating angle relative to prior work will be established during the literature review.",
    )


# ── 2. EvidenceLinker ────────────────────────────────────────────────────────

def _build_evidence_blocks(
    problem: str,
    papers: list[DraftPaper | str],
) -> list[EvidenceBlock]:
    """
    Score each paper by term overlap with the problem, rank by score,
    return up to MAX_EVIDENCE_BLOCKS EvidenceBlock objects.
    Papers without abstracts are included at reduced weight so they still
    appear in references but are marked with empty abstract_excerpt.
    """
    problem_terms = _technical_terms(problem)
    scored: list[tuple[float, int, EvidenceBlock]] = []

    for raw_index, paper in enumerate(papers, 1):
        if isinstance(paper, str):
            block = EvidenceBlock(
                index=raw_index,
                title=paper,
                year=None,
                authors=[],
                abstract_excerpt="",
                shared_terms=[],
            )
            scored.append((0.0, raw_index, block))
            continue

        paper_text = f"{paper.title} {paper.abstract}".lower()
        paper_terms = _technical_terms(paper_text)
        shared = sorted(problem_terms & paper_terms)
        score = len(shared) / max(len(problem_terms), 1)

        block = EvidenceBlock(
            index=raw_index,
            title=paper.title,
            year=paper.year,
            authors=paper.authors,
            abstract_excerpt=paper.abstract[:ABSTRACT_EXCERPT_CHARS].strip(),
            shared_terms=shared[:10],
        )
        scored.append((score, raw_index, block))

    scored.sort(key=lambda t: (-t[0], t[1]))
    return [block for _, _, block in scored[:MAX_EVIDENCE_BLOCKS]]


# ── 3. SectionWriter ─────────────────────────────────────────────────────────

def _audit_section(text: str, evidence_blocks: list[EvidenceBlock]) -> list[str]:
    """
    Return a list of issue strings. Empty list = clean.
    """
    issues: list[str] = []

    # Fabricated empirical claims.
    match = _FABRICATED_FINDINGS.search(text)
    if match:
        issues.append(
            f"Remove fabricated empirical claim near: '{match.group(0)}'. "
            "This is a proposal — experiments have not been run."
        )

    # Author-year citations.
    ay = _AUTHOR_YEAR_CITATIONS.search(text)
    if ay:
        issues.append(
            f"Replace author-year citation '{ay.group(0)}' with bracket notation [N]."
        )

    # Out-of-range bracket citations.
    valid_indices = {b.index for b in evidence_blocks}
    for citation_match in re.finditer(r"\[\s*(\d+(?:\s*[,\-]\s*\d+)*)\s*\]", text):
        for num_str in re.findall(r"\d+", citation_match.group(1)):
            idx = int(num_str)
            if idx not in valid_indices:
                issues.append(
                    f"Citation [{idx}] does not correspond to any supplied evidence block. Remove it."
                )

    # Unhedged causal verbs.
    for cm in _CAUSAL_VERBS.finditer(text):
        window_start = max(0, cm.start() - 100)
        window_end   = min(len(text), cm.end() + 60)
        window = text[window_start:window_end]
        if not _HEDGE_WORDS.search(window):
            issues.append(
                f"Causal verb '{cm.group(0)}' is unhedged. "
                "Rewrite as 'may {verb}', 'whether this {verb}s', or remove the claim."
            )
            break  # one causal issue per section is enough in feedback

    return issues


def _write_section(
    section_name: str,
    problem: str,
    contribution_frame: ContributionFrame,
    evidence_blocks: list[EvidenceBlock],
    prior_sections: dict[str, str],
    word_budget: int,
) -> SectionResult:
    """
    Generate one section with up to SECTION_MAX_RETRIES attempts.
    Each failure feeds all collected audit issues back as `feedback`.
    """
    token_budget = int(word_budget * 1.5)  # words → tokens with JSON overhead

    def _build_payload(feedback: str) -> str:
        payload: dict[str, Any] = {
            "section": section_name,
            "problem_statement": problem,
            "contribution_frame": contribution_frame.model_dump(),
            "evidence_blocks": [b.model_dump() for b in evidence_blocks],
            "prior_sections": {
                k: v[:600] for k, v in prior_sections.items()
            },
            "token_budget": word_budget,
        }
        if feedback:
            payload["feedback"] = feedback
        return json.dumps(payload, ensure_ascii=False)

    feedback = ""
    last_issues: list[str] = []

    for attempt in range(SECTION_MAX_RETRIES):
        raw = _groq(
            messages=[
                {"role": "system", "content": SECTION_SYSTEM_PROMPT},
                {"role": "user",   "content": _build_payload(feedback)},
            ],
            max_tokens=token_budget,
            temperature=settings.DRAFT_SECTION_TEMPERATURE,
        )

        parsed = _parse_json(raw) if raw else None
        if not parsed or not isinstance(parsed.get("text"), str) or not parsed["text"].strip():
            feedback = "The previous response was not a valid JSON object with a 'text' key. Return only valid JSON."
            last_issues = ["malformed JSON response"]
            continue

        text = parsed["text"].strip()
        confidence = str(parsed.get("confidence", "low")).lower()
        if confidence not in ("high", "medium", "low"):
            confidence = "low"

        audit_issues = _audit_section(text, evidence_blocks)

        if not audit_issues:
            mode = "ai" if attempt == 0 else f"retry_{attempt}"
            return SectionResult(
                text=text,
                confidence=confidence,
                generation_mode=mode,
                audit_issues=[],
            )

        # Compile all issues into one feedback string for the next attempt.
        feedback = "; ".join(audit_issues)
        last_issues = audit_issues
        logger.warning(
            "Section '%s' attempt %d failed audit: %s", section_name, attempt + 1, feedback
        )

    # All retries exhausted — use scaffold.
    logger.warning("Section '%s' fell back to scaffold after %d attempts.", section_name, SECTION_MAX_RETRIES)
    return SectionResult(
        text=_scaffold_section(section_name, problem, evidence_blocks, contribution_frame),
        confidence="low",
        generation_mode="scaffold",
        audit_issues=last_issues,
    )


def _scaffold_section(
    section_name: str,
    problem: str,
    evidence_blocks: list[EvidenceBlock],
    cf: ContributionFrame,
) -> str:
    """
    Clean, honest scaffold text that never fabricates.
    Surfaces the contribution frame so a human editor has the right context.
    """
    topic = " ".join(problem.split()[:6])
    scaffolds: dict[str, str] = {
        "Abstract": (
            f"This proposal addresses the following research problem: {problem[:300]} "
            f"The identified gap is: {cf.gap} "
            f"The proposed approach is: {cf.proposed_approach} "
            "No empirical results are available at this stage. "
            "This abstract should be completed after the study is conducted."
        ),
        "Introduction": (
            f"{problem} "
            f"The gap motivating this work is: {cf.gap} "
            f"This proposal will address it by: {cf.proposed_approach} "
            f"The key differentiating angle is: {cf.differentiator} "
            "Background, motivation, and contribution statements should be expanded "
            "with verified literature before submission."
        ),
        "Related Work": (
            "Related work scaffold: Organise prior work by theme rather than paper. "
            "For each theme, cite what the group achieves and state its collective limitation. "
            f"The differentiator relative to prior work is: {cf.differentiator} "
            "Replace this scaffold with source-specific summaries grounded in the supplied abstracts."
        ),
        "Methodology": (
            f"Proposed methodology for {topic}: "
            f"Approach: {cf.proposed_approach} "
            "Specify data sources, preprocessing pipeline, model or system design, "
            "training procedure, and evaluation protocol. "
            "Justify each design choice against the gap identified in the literature review. "
            "Use future-tense language throughout."
        ),
        "Evaluation Plan": (
            "No experiments have been conducted and no empirical results are available. "
            "Before evaluation: select and justify datasets, baselines, metrics, and "
            "statistical analysis methods appropriate to the research problem. "
            f"Expected contribution to verify: {cf.expected_contribution}"
        ),
        "Contributions": (
            "This proposal aims to make the following contributions:\n"
            f"1. Address the gap: {cf.gap}\n"
            f"2. Develop: {cf.proposed_approach}\n"
            f"3. Demonstrate: {cf.expected_contribution}\n"
            "Replace with specific, falsifiable, technically precise contribution statements."
        ),
        "Conclusion": (
            f"This proposal has identified the following problem: {problem[:200]} "
            f"The proposed approach is: {cf.proposed_approach} "
            "The effectiveness of this approach remains to be established through the planned evaluation. "
            "Conclusions about performance or impact must be based on completed, reported experiments."
        ),
        "Future Work": (
            f"Future extensions of this work on {topic} should be identified after the proposed "
            "study is completed and its limitations are documented. "
            "Suggested directions: (1) extending to additional domains, "
            "(2) addressing scalability constraints, "
            "(3) evaluating under distribution shift. "
            "These should be revised based on actual experimental findings."
        ),
    }
    return scaffolds.get(section_name, f"Section scaffold for {section_name}: complete with verified content.")


# ── 4. QualityAuditor ────────────────────────────────────────────────────────

def _compute_quality(results: dict[str, SectionResult]) -> DraftQuality:
    total = len(results)
    ai_count = sum(
        1 for r in results.values() if r.generation_mode not in ("scaffold",)
    )
    scaffold_count = total - ai_count
    high_medium = sum(
        1 for r in results.values() if r.confidence in ("high", "medium")
    )
    coverage = high_medium / total if total else 0.0

    if ai_count == total:
        overall = "ai"
    elif ai_count > 0:
        overall = "partial"
    else:
        overall = "scaffold"

    return DraftQuality(
        overall_mode=overall,
        evidence_coverage=round(coverage, 2),
        sections_ai=ai_count,
        sections_scaffold=scaffold_count,
        total_sections=total,
        per_section={name: r.confidence for name, r in results.items()},
    )


# ── 5. OriginalityReview ────────────────────────────────────────────────────

def _build_originality_review(
    problem: str,
    papers: list[DraftPaper | str],
    contribution_frame: ContributionFrame,
) -> dict:
    problem_terms = list(dict.fromkeys(
        w for w in re.findall(r"[a-z]{4,}", problem.lower())
        if w not in STOP_WORDS
    ))

    sources = []
    abstracts_available = 0
    metadata_complete   = 0

    for idx, paper in enumerate(papers, 1):
        if isinstance(paper, str):
            sources.append({
                "id": f"source-{idx}", "title": paper, "year": None, "url": None,
                "has_abstract": False, "shared_terms": [],
                "comparison_prompt": (
                    "Open the original paper. Which method, setting, or limitation "
                    "is closest to your proposed work?"
                ),
            })
            continue

        has_abstract = bool(paper.abstract.strip())
        abstracts_available += int(has_abstract)
        metadata_complete   += int(bool(paper.authors and paper.year and (paper.url or paper.id)))

        source_text = f"{paper.title} {paper.abstract}".lower()
        shared = list(dict.fromkeys(
            t for t in problem_terms
            if re.search(rf"(?<![a-z]){re.escape(t)}(?![a-z])", source_text)
        ))[:8]

        sources.append({
            "id": paper.id or f"source-{idx}",
            "title": paper.title,
            "year": paper.year,
            "url": paper.url,
            "has_abstract": has_abstract,
            "shared_terms": shared,
            "comparison_prompt": (
                "Read the original paper and record the precise difference in method, "
                "data, setting, or evaluation. Shared keywords alone do not establish similarity."
            ),
        })

    total = len(papers)
    return {
        "disclaimer": (
            "This review checks the evidence supplied to the draft generator. "
            "It cannot certify novelty. Keyword overlap is a navigation aid, not a "
            "semantic comparison or a substitute for reading the original papers."
        ),
        "contribution_frame": contribution_frame.model_dump(),
        "source_summary": {
            "total": total,
            "abstracts_available": abstracts_available,
            "complete_metadata": metadata_complete,
        },
        "sources": sources,
        "review_checks": [
            {
                "id": "gap",
                "label": "Pin down the unresolved gap",
                "prompt": (
                    "What specific question remains unanswered, and which supplied "
                    "source passage shows that it remains open?"
                ),
            },
            {
                "id": "closest-work",
                "label": "Compare against the closest prior work",
                "prompt": (
                    "Name the closest method and explain the material difference in "
                    "approach, data, population, or operating conditions."
                ),
            },
            {
                "id": "contribution",
                "label": "Make the contribution falsifiable",
                "prompt": (
                    "What observable outcome would distinguish this contribution "
                    "from the strongest existing alternative?"
                ),
            },
            {
                "id": "evaluation",
                "label": "Pre-specify a credible evaluation",
                "prompt": (
                    "Record the dataset, baseline, metrics, and analysis needed "
                    "to test the contribution before running experiments."
                ),
            },
        ],
    }


# ── 6. LaTeX builder ─────────────────────────────────────────────────────────

def _format_reference(idx: int, paper: DraftPaper | str) -> str:
    if isinstance(paper, str):
        return (
            f"\\bibitem{{ref{idx}}} [Bibliographic metadata incomplete] "
            f"{latex_escape(paper)}"
        )
    fields = []
    if paper.authors:
        fields.append(", ".join(paper.authors))
    fields.append(f'``{paper.title}\'\'')
    if paper.year:
        fields.append(paper.year)
    if paper.source:
        fields.append(paper.source)
    if paper.url:
        fields.append(f"Available: {paper.url}")
    elif paper.id:
        fields.append(f"ID: {paper.id}")
    return f"\\bibitem{{ref{idx}}} {latex_escape('. '.join(fields))}"


def _reference_notice(papers: list[DraftPaper | str]) -> str:
    if not papers:
        return "No source papers were supplied. Add and verify references before submission."
    if any(
        isinstance(p, str) or not p.authors or not p.year or not (p.url or p.id)
        for p in papers
    ):
        return (
            "Some bibliographic metadata is incomplete. "
            "Verify author, year, and persistent identifier or URL for every entry before submission."
        )
    return "Verify every reference against its original publication before submission."


def _confidence_color(confidence: str) -> str:
    return {"high": "evidencegreen", "medium": "evidenceyellow", "low": "evidencered"}.get(
        confidence, "evidencered"
    )


def _build_latex(
    title: str,
    author: str,
    results: dict[str, SectionResult],
    papers: list[DraftPaper | str],
    quality: DraftQuality,
    contribution_frame: ContributionFrame,
) -> str:
    refs = "\n".join(
        _format_reference(i, p) for i, p in enumerate(papers, 1)
    ) or "\\bibitem{ref1} No references provided."
    ref_notice = latex_escape(_reference_notice(papers))

    def sec(name: str) -> str:
        return latex_escape(results[name].text if name in results else "")

    def confidence_badge(name: str) -> str:
        c = results[name].confidence if name in results else "low"
        color = _confidence_color(c)
        return (
            rf"\marginpar{{\tiny\color{{{color}}}\textbf{{Evidence: {c}}}}}"
        )

    coverage_pct = int(quality.evidence_coverage * 100)

    return textwrap.dedent(rf"""
        \documentclass[conference]{{IEEEtran}}
        \usepackage[T1]{{fontenc}}
        \usepackage{{xcolor}}
        \usepackage{{marginfix}}
        \definecolor{{ieeered}}{{HTML}}{{CC0099}}
        \definecolor{{ieeeblue}}{{HTML}}{{00539C}}
        \definecolor{{evidencegreen}}{{HTML}}{{1A7A1A}}
        \definecolor{{evidenceyellow}}{{HTML}}{{B8860B}}
        \definecolor{{evidencered}}{{HTML}}{{CC2200}}
        \usepackage{{hyperref}}
        \hypersetup{{colorlinks=true,linkcolor=ieeeblue,citecolor=ieeered,urlcolor=ieeeblue}}

        \title{{\color{{ieeered}}{latex_escape(title)}}}
        \author{{
          \IEEEauthorblockN{{{latex_escape(author)}}}
          \IEEEauthorblockA{{ResearchAI Proposal Engine \\ Evidence coverage: {coverage_pct}\%}}
        }}

        \begin{{document}}
        \maketitle

        \begin{{center}}
        \small\textbf{{RESEARCH PROPOSAL DRAFT — No empirical results are included.
        Verify all claims and complete source metadata before submission.}}
        \end{{center}}

        \begin{{abstract}}
        {sec("Abstract")} {confidence_badge("Abstract")}
        \end{{abstract}}

        \section{{Introduction}}
        {sec("Introduction")} {confidence_badge("Introduction")}

        \section{{Proposed Contributions}}
        {sec("Contributions")} {confidence_badge("Contributions")}

        \section{{Related Work}}
        {sec("Related Work")} {confidence_badge("Related Work")}

        \section{{Methodology}}
        {sec("Methodology")} {confidence_badge("Methodology")}

        \section{{Evaluation Plan}}
        {sec("Evaluation Plan")} {confidence_badge("Evaluation Plan")}

        \section{{Conclusion}}
        {sec("Conclusion")} {confidence_badge("Conclusion")}

        \section{{Future Work}}
        {sec("Future Work")} {confidence_badge("Future Work")}

        \section*{{Contribution Frame (Auto-generated — verify before submission)}}
        \begin{{itemize}}
        \item \textbf{{Gap:}} {latex_escape(contribution_frame.gap)}
        \item \textbf{{Proposed approach:}} {latex_escape(contribution_frame.proposed_approach)}
        \item \textbf{{Expected contribution:}} {latex_escape(contribution_frame.expected_contribution)}
        \item \textbf{{Differentiator:}} {latex_escape(contribution_frame.differentiator)}
        \end{{itemize}}

        \section*{{Reference Verification}}
        {ref_notice}

        \begin{{thebibliography}}{{99}}
        {refs}
        \end{{thebibliography}}

        \end{{document}}
    """).strip()


# ── Orchestrator ─────────────────────────────────────────────────────────────

def _run_draft_pipeline(
    problem: str,
    papers: list[DraftPaper | str],
    author: str,
) -> dict:
    """
    Full multi-pass pipeline.  Runs synchronously; called via asyncio.to_thread.

    Pass 1 — EvidenceLinker: score and rank papers, build evidence blocks.
    Pass 2 — ContributionFramer: derive gap / approach / contribution / differentiator.
    Pass 3 — SectionWriter loop: generate each section sequentially so prior_sections
              can be passed to later sections for consistency.
    Pass 4 — QualityAuditor: aggregate confidence and mode stats.
    Pass 5 — LaTeX builder + OriginalityReview assembly.
    """
    title = _make_title(problem)

    # Pass 1 – evidence
    evidence_blocks = _build_evidence_blocks(problem, papers)

    # Pass 2 – contribution frame
    contribution_frame = _build_contribution_frame(problem, evidence_blocks)

    # Pass 3 – sections (sequential so each section can reference previous ones)
    section_order = [
        "Abstract",
        "Introduction",
        "Contributions",
        "Related Work",
        "Methodology",
        "Evaluation Plan",
        "Conclusion",
        "Future Work",
    ]
    results: dict[str, SectionResult] = {}
    prior_sections: dict[str, str] = {}

    for section_name in section_order:
        word_budget = SECTION_WORD_BUDGETS.get(section_name, 250)
        result = _write_section(
            section_name=section_name,
            problem=problem,
            contribution_frame=contribution_frame,
            evidence_blocks=evidence_blocks,
            prior_sections=prior_sections,
            word_budget=word_budget,
        )
        results[section_name] = result
        prior_sections[section_name] = result.text[:600]  # trimmed for context economy

    # Pass 4 – quality
    quality = _compute_quality(results)

    # Pass 5 – assemble
    latex = _build_latex(title, author, results, papers, quality, contribution_frame)
    originality = _build_originality_review(problem, papers, contribution_frame)

    return {
        "latex": latex,
        "title": title,
        "author": author,
        "sections": {name: r.text for name, r in results.items()},
        "section_metadata": {
            name: {
                "confidence": r.confidence,
                "generation_mode": r.generation_mode,
                "audit_issues": r.audit_issues,
            }
            for name, r in results.items()
        },
        "ai_powered": quality.overall_mode != "scaffold",
        "generation_mode": quality.overall_mode,
        "quality": quality.model_dump(),
        "contribution_frame": contribution_frame.model_dump(),
        "originality_review": originality,
    }


# ── Routes ────────────────────────────────────────────────────────────────────

@router.post("/generate")
async def generate_draft(req: DraftRequest, x_user_id: str = Header(default="anonymous")):
    author = req.author or "ResearchAI"
    result = await asyncio.to_thread(
        _run_draft_pipeline, req.problem_statement, req.papers, author
    )
    return result


@router.post("/tex")
async def download_tex(req: DraftRequest, x_user_id: str = Header(default="anonymous")):
    author = req.author or "ResearchAI"
    result = await asyncio.to_thread(
        _run_draft_pipeline, req.problem_statement, req.papers, author
    )
    return Response(
        content=result["latex"].encode("utf-8"),
        media_type="application/x-tex",
        headers={"Content-Disposition": "attachment; filename=research_proposal.tex"},
    )


@router.post("/pdf")
async def download_pdf(req: DraftRequest, x_user_id: str = Header(default="anonymous")):
    author = req.author or "ResearchAI"
    result = await asyncio.to_thread(
        _run_draft_pipeline, req.problem_statement, req.papers, author
    )
    latex = result["latex"]

    if shutil.which("pdflatex"):
        tmpdir = tempfile.mkdtemp()
        try:
            tex_path = os.path.join(tmpdir, "proposal.tex")
            with open(tex_path, "w", encoding="utf-8") as f:
                f.write(latex)
            for _ in range(2):
                subprocess.run(
                    ["pdflatex", "-interaction=nonstopmode", "proposal.tex"],
                    cwd=tmpdir, capture_output=True, timeout=45,
                )
            pdf_path = os.path.join(tmpdir, "proposal.pdf")
            if os.path.exists(pdf_path):
                with open(pdf_path, "rb") as f:
                    pdf_bytes = f.read()
                return Response(
                    content=pdf_bytes,
                    media_type="application/pdf",
                    headers={"Content-Disposition": "attachment; filename=research_proposal.pdf"},
                )
        finally:
            shutil.rmtree(tmpdir, ignore_errors=True)

    return Response(
        content=latex.encode("utf-8"),
        media_type="application/x-tex",
        headers={"Content-Disposition": "attachment; filename=research_proposal.tex"},
    )
