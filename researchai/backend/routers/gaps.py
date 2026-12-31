from fastapi import APIRouter, Header
from pydantic import BaseModel
from collections import Counter
import asyncio
import re
import httpx
import logging
from config import settings
from services.rag.pdf_parser import PDFParser
from services.llm import groq_chat_completion_with_fallback

router = APIRouter()
logger = logging.getLogger(__name__)

GROQ_API_KEY = settings.GROQ_API_KEY or ""
GROQ_MODEL = settings.GROQ_PRIMARY_MODEL or settings.GROQ_MODEL

STOPWORDS = {
    "the","a","an","and","or","of","in","to","for","is","are","was","were",
    "with","that","this","it","as","be","by","on","at","from","we","our",
    "their","these","such","which","have","has","been","can","also","using",
    "based","paper","propose","show","results","method","approach","model",
    "data","learning","deep","neural","network","networks","task","tasks",
    "performance","training","trained","evaluation","dataset","datasets",
}

class GapRequest(BaseModel):
    paper_ids: list[str]
    topic: str
    abstracts: list[str] = []
    papers: list[dict] = []

# ── helpers ───────────────────────────────────────────────────────────────────

def groq_complete(prompt: str, max_tokens: int | None = None) -> str:
    if not GROQ_API_KEY:
        return ""
    try:
        resp = groq_chat_completion_with_fallback(
            GROQ_API_KEY,
            model=GROQ_MODEL,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You are a senior research analyst. Read the complete supplied paper text, including results, limitations, discussion, and conclusions. "
                        "Do not generate generic gaps. Identify only gaps supported by findings or explicit limitations in the selected papers. "
                        "Cite the paper title or paper ID for every claim. Output no preamble or markdown."
                    ),
                },
                {"role": "user", "content": prompt},
            ],
            max_tokens=max_tokens or settings.LLM_GAP_MAX_OUTPUT_TOKENS,
            temperature=0.2,
        )
        return resp.choices[0].message.content.strip()
    except Exception as exc:
        logger.warning(
            "Gap analysis generation failed provider=groq model=%s error=%s",
            GROQ_MODEL,
            type(exc).__name__,
        )
        return ""

async def fetch_paper_full_text(paper: dict) -> tuple[str, str]:
    """Download and parse an arXiv PDF; return (text, status)."""
    pdf_url = str(paper.get("pdf_url") or "").strip()
    paper_id = str(paper.get("id") or "")
    if not pdf_url and paper_id:
        pdf_url = f"https://arxiv.org/pdf/{paper_id}.pdf"
    if not pdf_url:
        return "", "No PDF URL supplied"

    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(60.0, connect=15.0), follow_redirects=True) as client:
            response = await client.get(pdf_url)
            response.raise_for_status()
            content_type = response.headers.get("content-type", "").lower()
            if "pdf" not in content_type and not response.content.startswith(b"%PDF"):
                return "", "PDF endpoint did not return a PDF"

        pages = await asyncio.to_thread(PDFParser.extract_from_bytes, response.content)
        text = "\n".join(str(page.get("text") or "") for page in pages)
        text = re.sub(r"\s+", " ", text).strip()
        if len(text) < 500:
            return "", "Extracted text was too short"
        return text[:50000], "Full text downloaded and parsed"
    except Exception as exc:
        return "", f"PDF unavailable: {type(exc).__name__}"

def tokenize(text: str) -> list[str]:
    return [w for w in re.findall(r"[a-z]{4,}", text.lower()) if w not in STOPWORDS]

# ── AI gap analysis ───────────────────────────────────────────────────────────

async def analyze_gaps_ai(abstracts: list[str], topic: str, papers: list[dict] | None = None) -> dict:
    selected_papers = papers or []
    source_text = []
    full_text_status: list[str] = []
    for i, abstract in enumerate(abstracts[:10]):
        paper = selected_papers[i] if i < len(selected_papers) else {}
        paper_id = str(paper.get("id") or f"paper_{i + 1}")
        title = str(paper.get("title") or f"Selected Paper {i + 1}")
        full_text_status.append(f"{title} ({paper_id}): Abstract-only fast analysis")
        source_text.append(
            f"SOURCE {i + 1} — ID: {paper_id}\n"
            f"Title: {title}\n"
            f"Abstract: {abstract.strip()}\n"
            f"Paper evidence: {abstract.strip()[:4000]}"
        )

    abstracts_text = "\n\n".join(source_text)

    gap_prompt = f"""Analyze only the supplied sources below for the topic: "{topic}".

{abstracts_text}

Identify 5-8 evidence-based research gaps. Read the supplied abstracts and paper evidence before answering. A valid gap must:
- Cross-check or compare the selected papers' reported limitations, negative findings, missing baselines, dataset constraints, evaluation weaknesses, or unresolved discussion points
- Explain which supplied source(s) support the gap and quote or closely paraphrase the reported evidence
- Name the limitation or missing capability, not a keyword or broad theme
- Suggest a concrete, testable future research direction
- Include the source title or paper ID for every gap
- Be original to the supplied literature and not include terms or findings from unrelated papers

Do not infer a gap merely because it is absent. Do not repeat the same gap. Do not infer methods or results that are not stated in the abstracts.
Output exactly one gap per line as a complete sentence. No numbering, bullets, headings, or markdown."""

    cluster_prompt = f"""Use only the supplied sources below to identify 4 thematic clusters for the topic "{topic}".

{abstracts_text}

Each line must contain 5-6 meaningful terms that occur in or directly describe the supplied abstracts.
The four clusters must be mutually distinct and specific to this topic. Do not include generic method words or terms absent from the sources.
Output exactly 4 lines, with terms separated by commas. No labels, numbering, or markdown."""

    gaps_raw, clusters_raw = await asyncio.gather(
        asyncio.to_thread(
            groq_complete, gap_prompt, max_tokens=settings.LLM_GAP_MAX_OUTPUT_TOKENS
        ),
        asyncio.to_thread(groq_complete, cluster_prompt, max_tokens=256),
    )

    if gaps_raw:
        source_refs = []
        for i, abstract in enumerate(abstracts[:10]):
            paper = (papers or [])[i] if papers and i < len(papers) else {}
            source_refs.append(str(paper.get("id") or f"paper_{i + 1}").lower())
            if paper.get("title"):
                source_refs.append(str(paper["title"]).lower())

        gaps = []
        for raw_gap in gaps_raw.split("\n"):
            gap = raw_gap.strip(" -*•\t0123456789. ")
            gap_lower = gap.lower()
            if len(gap) > 30 and any(ref and ref in gap_lower for ref in source_refs):
                gaps.append(gap)
            elif len(gap) > 30 and gap_lower.startswith(("the evidence", "future work", "the supplied", "in ")):
                # Conservative: preserve only clearly source-oriented prose.
                gaps.append(gap)
        gaps = gaps[:8]
        if not gaps:
            gaps = _fallback_gaps(abstracts, topic, papers)
    else:
        gaps = _fallback_gaps(abstracts, topic, papers)

    if clusters_raw:
        clusters = []
        for line in clusters_raw.split("\n"):
            line = line.strip()
            if line:
                words = [w.strip() for w in re.split(r"[,;]", line) if w.strip()][:6]
                if words:
                    clusters.append(words)
        clusters = clusters[:4]
    else:
        clusters = _fallback_clusters(abstracts)

    return {"gaps": gaps, "clusters": clusters, "source_status": full_text_status}

# ── fallback (no API key) ─────────────────────────────────────────────────────

def _fallback_gaps(abstracts: list[str], topic: str, papers: list[dict] | None = None) -> list[str]:
    if not abstracts:
        return [f"No abstracts were supplied, so a specific evidence-based gap in {topic} could not be identified."]

    gaps: list[str] = []
    limitation_markers = (
        r"\b(however|but|limited|limitation|limitations|challeng|lack|lacks|missing|remains|remain|not addressed|unresolved|gap|fail|failure|difficult|underexplored)\b"
    )

    for i, abstract in enumerate(abstracts[:10]):
        paper = (papers or [])[i] if papers and i < len(papers) else {}
        paper_id = str(paper.get("id") or f"paper_{i + 1}")
        title = str(paper.get("title") or f"Selected Paper {i + 1}")

        sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", abstract.strip()) if len(s.strip()) > 25]
        evidence = next((s for s in sentences if re.search(limitation_markers, s, re.I)), "")

        if evidence:
            gaps.append(
                f"The evidence from {title} ({paper_id}) indicates {evidence} Future work should directly address this unresolved limitation in {topic}."
            )
        else:
            gaps.append(
                f"The supplied abstract for {title} ({paper_id}) does not report an explicit limitation or unresolved validation need; future work should examine this absence rather than assume a methodological gap."
            )

    unique: list[str] = []
    for gap in gaps:
        normalized = re.sub(r"[^a-z0-9]+", " ", gap.lower()).strip()
        if normalized not in {re.sub(r"[^a-z0-9]+", " ", g.lower()).strip() for g in unique}:
            unique.append(gap)
    return unique[:8]

def _fallback_clusters(abstracts: list[str]) -> list[list[str]]:
    if not abstracts:
        return []

    clusters: list[list[str]] = []
    for abstract in abstracts[:4]:
        tokens = tokenize(abstract)
        freq = Counter(tokens)
        terms = [term for term, _ in freq.most_common(6)]
        if terms:
            clusters.append(terms)

    if len(clusters) < 4:
        all_tokens = [term for abstract in abstracts for term in tokenize(abstract)]
        remaining = [term for term, _ in Counter(all_tokens).most_common(24)]
        seen = {term for cluster in clusters for term in cluster}
        remaining = [term for term in remaining if term not in seen]
        while remaining and len(clusters) < 4:
            clusters.append(remaining[:6])
            remaining = remaining[6:] 

    return clusters[:4]

# ── route ─────────────────────────────────────────────────────────────────────

@router.post("/analyze")
async def analyze_gaps(req: GapRequest, x_user_id: str = Header(default="anonymous")):
    # Deduplicate and align papers/abstracts to prevent stale or mismatched data.
    papers = req.papers[:10]
    if papers:
        seen_ids: set[str] = set()
        seen_abstracts: set[str] = set()
        cleaned_papers: list[dict] = []
        cleaned_abstracts: list[str] = []
        for i, paper in enumerate(papers):
            paper_id = str(paper.get("id") or (req.paper_ids[i] if i < len(req.paper_ids) else f"paper_{i + 1}"))
            abstract = str(paper.get("abstract") or (req.abstracts[i] if i < len(req.abstracts) else "")).strip()
            abstract_key = re.sub(r"\s+", " ", abstract.lower())
            if paper_id in seen_ids or not abstract or len(abstract) < 80 or abstract_key in seen_abstracts:
                continue
            seen_ids.add(paper_id)
            seen_abstracts.add(abstract_key)
            cleaned_papers.append({**paper, "id": paper_id})
            cleaned_abstracts.append(abstract)
    else:
        cleaned_papers = [
            {"id": paper_id}
            for i, paper_id in enumerate(req.paper_ids[:10])
        ]
        cleaned_abstracts = []
        seen_abstracts = set()
        for abstract in req.abstracts[:10]:
            abstract = abstract.strip()
            abstract_key = re.sub(r"\s+", " ", abstract.lower())
            if abstract and len(abstract) >= 80 and abstract_key not in seen_abstracts:
                seen_abstracts.add(abstract_key)
                cleaned_abstracts.append(abstract)

    if len(cleaned_abstracts) < 2:
        return {
            "gaps": ["At least two distinct papers with substantive abstracts are required to identify evidence-based cross-paper research gaps."],
            "clusters": [],
        }

    if GROQ_API_KEY:
        result = await analyze_gaps_ai(cleaned_abstracts, req.topic, cleaned_papers)
    else:
        result = {
            "gaps": _fallback_gaps(cleaned_abstracts, req.topic, cleaned_papers),
            "clusters": _fallback_clusters(cleaned_abstracts),
            "source_status": ["Abstract-only fast analysis fallback" for _ in cleaned_papers],
        }
    return result
