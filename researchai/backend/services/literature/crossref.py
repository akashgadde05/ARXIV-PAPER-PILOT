import httpx
from typing import List, Dict, Any, Optional
import logging

logger = logging.getLogger("researchai.literature.crossref")

class CrossrefClient:
    BASE_URL = "https://api.crossref.org/works"

    async def search(self, query: str, rows: int = 10) -> List[Dict[str, Any]]:
        params = {
            "query": query,
            "rows": rows,
            "sort": "relevance",
        }
        headers = {
            "User-Agent": "ResearchAI-AutonomousScientist/2.0 (mailto:researcher@researchai.io)"
        }
        try:
            async with httpx.AsyncClient(timeout=15.0, headers=headers) as client:
                resp = await client.get(self.BASE_URL, params=params)
                if resp.status_code != 200:
                    logger.warning(f"Crossref responded with status {resp.status_code}")
                    return []
                data = resp.json()
                
            papers = []
            items = data.get("message", {}).get("items", [])
            for item in items:
                title_list = item.get("title", [])
                title = title_list[0] if title_list else ""
                if not title:
                    continue
                    
                authors = []
                for author in item.get("author", []):
                    name_parts = [author.get("given", ""), author.get("family", "")]
                    full_name = " ".join(p for p in name_parts if p).strip()
                    if full_name:
                        authors.append(full_name)
                        
                published = item.get("published-print") or item.get("published-online") or {}
                date_parts = published.get("date-parts", [[]])[0]
                year = str(date_parts[0]) if date_parts else "N/A"
                
                doi = item.get("DOI")
                url = item.get("URL") or (f"https://doi.org/{doi}" if doi else "")
                container_title = item.get("container-title", [])
                venue = container_title[0] if container_title else "Journal/Conference"
                citation_count = item.get("is-referenced-by-count", 0)
                
                papers.append({
                    "id": f"cr_{doi.replace('/', '_')}" if doi else title[:20],
                    "title": title.strip(),
                    "abstract": item.get("abstract", "").replace("<jats:p>", "").replace("</jats:p>", "").strip(),
                    "authors": authors,
                    "year": year,
                    "doi": doi,
                    "url": url,
                    "pdf_url": None,
                    "venue": venue,
                    "citation_count": citation_count,
                    "source": "crossref"
                })
            return papers
        except Exception as e:
            logger.error(f"Crossref search failed: {e}")
            return []
