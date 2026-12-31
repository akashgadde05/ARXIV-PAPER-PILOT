import httpx
from typing import List, Dict, Any, Optional
import logging

logger = logging.getLogger("researchai.literature.s2")

class SemanticScholarClient:
    BASE_URL = "https://api.semanticscholar.org/graph/v1/paper/search"

    async def search(self, query: str, limit: int = 15) -> List[Dict[str, Any]]:
        params = {
            "query": query,
            "limit": limit,
            "fields": "paperId,title,abstract,authors,year,venue,citationCount,externalIds,url,openAccessPdf"
        }
        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                resp = await client.get(self.BASE_URL, params=params)
                if resp.status_code != 200:
                    logger.warning(f"Semantic Scholar responded with status {resp.status_code}")
                    return []
                data = resp.json()
                
            papers = []
            for item in data.get("data", []):
                external_ids = item.get("externalIds") or {}
                arxiv_id = external_ids.get("ArXiv")
                doi = external_ids.get("DOI")
                pdf_info = item.get("openAccessPdf") or {}
                pdf_url = pdf_info.get("url")
                
                authors = [a.get("name", "") for a in item.get("authors", []) if a.get("name")]
                paper_id = item.get("paperId") or arxiv_id or doi or item.get("title", "")[:20]
                
                papers.append({
                    "id": f"s2_{paper_id}" if not arxiv_id else arxiv_id,
                    "title": item.get("title", "").strip(),
                    "abstract": (item.get("abstract") or "").strip(),
                    "authors": authors,
                    "year": str(item.get("year")) if item.get("year") else "N/A",
                    "doi": doi,
                    "url": item.get("url") or (f"https://arxiv.org/abs/{arxiv_id}" if arxiv_id else ""),
                    "pdf_url": pdf_url or (f"https://arxiv.org/pdf/{arxiv_id}.pdf" if arxiv_id else None),
                    "venue": item.get("venue") or "Conference/Journal",
                    "citation_count": item.get("citationCount") or 0,
                    "source": "semantic_scholar"
                })
            return papers
        except Exception as e:
            logger.error(f"Semantic Scholar search failed: {e}")
            return []
