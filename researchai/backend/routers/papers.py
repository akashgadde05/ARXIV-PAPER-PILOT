import logging
import xml.etree.ElementTree as ET
import asyncio

import httpx
from fastapi import APIRouter, Header, HTTPException, Query

from services.literature.crossref import CrossrefClient
from services.literature.semantic_scholar import SemanticScholarClient

router = APIRouter()
logger = logging.getLogger("researchai.papers")


async def _fallback_paper_search(query: str, max_results: int) -> list[dict]:
    semantic_scholar = SemanticScholarClient()
    crossref = CrossrefClient()
    results = await asyncio.gather(
        semantic_scholar.search(query, limit=max_results),
        crossref.search(query, rows=max_results),
        return_exceptions=True,
    )

    papers = []
    seen_titles = set()
    for result in results:
        if isinstance(result, list):
            for paper in result:
                title_key = " ".join(str(paper.get("title") or "").lower().split())
                if title_key and title_key not in seen_titles:
                    seen_titles.add(title_key)
                    papers.append(paper)
    return papers[:max_results]

@router.get("/search")
async def search_papers(
    query: str = Query(...),
    max: int = Query(10),
    x_user_id: str = Header(default="anonymous"),
):
    url = "https://export.arxiv.org/api/query"
    params = {
        "search_query": f"all:{query}",
        "start": 0,
        "max_results": max,
        "sortBy": "relevance",
    }
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(45.0, connect=10.0)) as client:
            resp = await client.get(url, params=params)
            resp.raise_for_status()
    except httpx.TimeoutException as exc:
        logger.warning("arXiv search timed out for query %r", query)
        raise HTTPException(
            status_code=504,
            detail="arXiv search timed out. Please try again.",
        ) from exc
    except httpx.RequestError as exc:
        logger.warning("arXiv search request failed for query %r: %s", query, exc)
        raise HTTPException(
            status_code=502,
            detail="Could not reach arXiv. Please try again.",
        ) from exc
    except httpx.HTTPStatusError as exc:
        logger.warning(
            "arXiv search returned HTTP %s for query %r",
            exc.response.status_code,
            query,
        )
        if exc.response.status_code == 429:
            fallback_papers = await _fallback_paper_search(query, max)
            if fallback_papers:
                return {"papers": fallback_papers}
            retry_after = exc.response.headers.get("retry-after")
            detail = "arXiv is temporarily rate-limited. Please try again shortly."
            if retry_after:
                detail = f"{detail} Retry after {retry_after} seconds."
            raise HTTPException(
                status_code=503,
                detail=detail,
                headers={"Retry-After": retry_after} if retry_after else None,
            ) from exc
        raise HTTPException(
            status_code=502,
            detail="arXiv search is temporarily unavailable. Please try again.",
        ) from exc

    ns = {
        "atom": "http://www.w3.org/2005/Atom",
        "arxiv": "http://arxiv.org/schemas/atom",
    }
    root = ET.fromstring(resp.text)
    papers = []
    for entry in root.findall("atom:entry", ns):
        pid_raw = entry.findtext("atom:id", default="", namespaces=ns)
        pid = pid_raw.split("/abs/")[-1].replace("/", "")
        authors = [
            a.findtext("atom:name", default="", namespaces=ns)
            for a in entry.findall("atom:author", ns)
        ]
        published = entry.findtext("atom:published", default="", namespaces=ns)
        year = published[:4] if published else "N/A"
        papers.append({
            "id": pid,
            "title": (entry.findtext("atom:title", default="", namespaces=ns) or "").strip(),
            "abstract": (entry.findtext("atom:summary", default="", namespaces=ns) or "").strip(),
            "authors": authors,
            "year": year,
            "url": f"https://arxiv.org/abs/{pid}",
            "pdf_url": f"https://arxiv.org/pdf/{pid}.pdf",
            "source": "arxiv",
        })
    return {"papers": papers}
