from fastapi import APIRouter, Query, Request
import httpx, xml.etree.ElementTree as ET
from db import save_history

router = APIRouter()

ARXIV = "https://export.arxiv.org/api/query"
NS = "http://www.w3.org/2005/Atom"

@router.get("/search")
async def search_papers(request: Request, query: str = Query(...), max: int = Query(10)):
    async with httpx.AsyncClient(timeout=20) as client:
        r = await client.get(ARXIV, params={
            "search_query": f"all:{query}",
            "start": 0,
            "max_results": max,
        })

    root = ET.fromstring(r.text)
    papers = []
    for entry in root.findall(f"{{{NS}}}entry"):
        arxiv_id = entry.find(f"{{{NS}}}id").text.split("/abs/")[-1]
        papers.append({
            "id": arxiv_id,
            "title": entry.find(f"{{{NS}}}title").text.strip(),
            "abstract": entry.find(f"{{{NS}}}summary").text.strip(),
            "authors": [a.find(f"{{{NS}}}name").text for a in entry.findall(f"{{{NS}}}author")],
            "year": entry.find(f"{{{NS}}}published").text[:4],
            "url": f"https://arxiv.org/abs/{arxiv_id}",
        })

    user_id = request.headers.get("X-User-Id")
    if user_id and papers:
        await save_history(user_id, "search", query, f"Found {len(papers)} papers for '{query}'")

    return {"papers": papers}
