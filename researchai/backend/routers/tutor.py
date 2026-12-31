import asyncio
import logging
import math
import re
from collections import Counter
from fastapi import APIRouter, Header
from pydantic import BaseModel, Field
from config import settings
from services.llm import groq_chat_completion_with_fallback

router = APIRouter()
logger = logging.getLogger(__name__)

GROQ_API_KEY = settings.GROQ_API_KEY or ""
GROQ_MODEL = settings.GROQ_PRIMARY_MODEL or settings.GROQ_MODEL

class ChatRequest(BaseModel):
    message: str
    history: list[dict] = Field(default_factory=list)
    context: dict = Field(default_factory=dict)


RAG_STOPWORDS = {
    "about", "after", "also", "and", "are", "for", "from", "have", "how",
    "into", "that", "the", "their", "then", "this", "with", "what", "when",
    "where", "which", "would", "could", "should", "please",
}


def _tokenize(text: str) -> list[str]:
    return [
        token
        for token in re.findall(r"[a-z0-9][a-z0-9._-]{2,}", text.lower())
        if token not in RAG_STOPWORDS
    ]


def _pipeline_chunks(context: dict) -> list[dict]:
    chunks: list[dict] = []

    topic = str(context.get("topic") or "").strip()
    if topic:
        chunks.append({"source": "PIPELINE", "label": "Research topic", "text": topic})

    selected_papers = context.get("selectedPapers") or context.get("papers") or []
    for index, paper in enumerate(selected_papers[:20], start=1):
        if not isinstance(paper, dict):
            continue
        title = str(paper.get("title") or "Untitled paper").strip()
        authors = paper.get("authors") or []
        author_text = ", ".join(str(author) for author in authors[:4])
        abstract = str(paper.get("abstract") or "").strip()
        year = str(paper.get("year") or "").strip()
        url = str(paper.get("url") or "").strip()
        text = (
            f"Title: {title}\n"
            f"Authors: {author_text or 'Not supplied'}\n"
            f"Year: {year or 'Not supplied'}\n"
            f"Abstract: {abstract or 'No abstract supplied'}\n"
            f"URL: {url or 'Not supplied'}"
        )
        chunks.append({
            "source": f"P{index}",
            "label": f"Paper {index}: {title}",
            "text": text,
        })

    gaps = context.get("gaps") or []
    for index, gap in enumerate(gaps[:20], start=1):
        if str(gap).strip():
            chunks.append({
                "source": f"G{index}",
                "label": f"Identified gap {index}",
                "text": str(gap).strip(),
            })

    problems = context.get("generatedProblems") or []
    if not problems:
        problems = context.get("problems") or []
    for index, problem in enumerate(problems[:20], start=1):
        if isinstance(problem, dict):
            text = "\n".join(
                str(part).strip()
                for part in (
                    f"Title: {problem.get('title') or ''}",
                    problem.get("paragraph") or "",
                    f"Research objective: {problem.get('research_objective') or ''}",
                )
                if str(part).strip()
            )
        else:
            text = str(problem).strip()
        if text:
            chunks.append({
                "source": f"PR{index}",
                "label": f"Problem statement {index}",
                "text": text,
            })

    draft = context.get("draft")
    if isinstance(draft, dict):
        draft_text = "\n".join(
            f"{name}: {text}"
            for name, text in (draft.get("sections") or {}).items()
            if str(text).strip()
        )
    elif isinstance(draft, str) and draft.strip():
        draft_text = draft.strip()
    else:
        draft_text = ""
    if draft_text:
        chunks.append({
            "source": "D1",
            "label": "Draft generator output",
            "text": draft_text[:12000],
        })

    return chunks


def retrieve_pipeline_context(
    message: str,
    context: dict,
    max_chunks: int = 6,
) -> list[dict]:
    """Rank evidence from the four pipeline stages with lexical retrieval."""
    chunks = _pipeline_chunks(context)
    if not chunks:
        return []

    query_tokens = set(_tokenize(message))
    if not query_tokens:
        return chunks[:max_chunks]

    document_frequency: Counter[str] = Counter()
    token_counts: list[Counter[str]] = []
    for chunk in chunks:
        counts = Counter(_tokenize(f"{chunk['label']} {chunk['text']}"))
        token_counts.append(counts)
        document_frequency.update(set(counts))

    ranked: list[tuple[float, dict]] = []
    for chunk, counts in zip(chunks, token_counts):
        score = 0.0
        length = sum(counts.values()) or 1
        for token in query_tokens:
            frequency = counts.get(token, 0)
            if not frequency:
                continue
            idf = math.log((len(chunks) + 1) / (document_frequency[token] + 1)) + 1.0
            score += idf * (frequency / length) * 100.0
        if chunk["source"] == "PIPELINE" and any(
            token in chunk["text"].lower() for token in query_tokens
        ):
            score += 1.0
        ranked.append((score, chunk))

    ranked.sort(key=lambda item: item[0], reverse=True)
    return [chunk for _, chunk in ranked[:max_chunks]]

def groq_chat(message: str, history: list[dict], context: dict | None = None) -> str:
    if not GROQ_API_KEY:
        return ""
    try:
        retrieved = retrieve_pipeline_context(message, context or {})
        evidence = "\n\n".join(
            f"[{chunk['source']}] {chunk['label']}\n{chunk['text'][:5000]}"
            for chunk in retrieved
        )
        messages = [
            {
                "role": "system",
                "content": (
                    "You are an evidence-grounded AI research tutor for the ResearchAI pipeline. "
                    "Answer only from the retrieved pipeline evidence supplied below. "
                    "Use paper findings for explanations and use gaps, problem statements, and draft output "
                    "for research decisions. Cite evidence with source labels such as [P1], [G1], [PR1], or [D1]. "
                    "Do not invent papers, findings, results, limitations, or citations. "
                    "If the retrieved evidence does not answer the question, state which pipeline data is missing "
                    "and name the next step: Paper Finder, Gap Identifier, Problem Generator, or Draft Generator. "
                    "Give concise, practical academic guidance under 300 words."
                ),
            }
            ,
            {
                "role": "system",
                "content": (
                    "Retrieved pipeline evidence:\n"
                    f"{evidence or 'No pipeline evidence is available.'}"
                ),
            },
        ]
        # Add conversation history (limit to last 6 turns to stay within token budget)
        for msg in history[-6:]:
            role = msg.get("role", "user")
            content = msg.get("content", "")
            if role in ("user", "assistant") and content:
                messages.append({"role": role, "content": content})
        messages.append({"role": "user", "content": message})

        resp = groq_chat_completion_with_fallback(
            GROQ_API_KEY,
            messages=messages,
            model=GROQ_MODEL,
            max_tokens=300,
            temperature=0.5,
        )
        return resp.choices[0].message.content.strip()
    except Exception as exc:
        logger.warning(
            "Tutor generation failed provider=groq model=%s error=%s",
            GROQ_MODEL,
            type(exc).__name__,
        )
        return ""

def fallback_response(message: str, context: dict | None = None) -> str:
    retrieved = retrieve_pipeline_context(message, context or {})
    if not retrieved:
        return (
            "No pipeline evidence is available yet. Complete Paper Finder to retrieve papers, "
            "then Gap Identifier, Problem Generator, and Draft Generator before asking for evidence-based guidance."
        )

    summary = []
    for chunk in retrieved[:4]:
        text = " ".join(chunk["text"].split())
        if len(text) > 280:
            text = text[:277].rstrip() + "..."
        summary.append(f"[{chunk['source']}] {text}")
    return (
        "I found the following evidence in the ResearchAI pipeline:\n\n"
        + "\n\n".join(summary)
        + "\n\nA provider is unavailable, so this is a retrieval-only summary and not a new finding."
    )

@router.post("/chat")
async def chat(req: ChatRequest, x_user_id: str = Header(default="anonymous")):
    response = await asyncio.to_thread(groq_chat, req.message, req.history, req.context)
    if not response:
        response = fallback_response(req.message, req.context)
    return {"response": response}
