import httpx
import xml.etree.ElementTree as ET
from typing import List, Dict, Any, Optional
import logging

logger = logging.getLogger("researchai.literature.arxiv")

class ArxivClient:
    BASE_URL = "https://export.arxiv.org/api/query"

    async def search(self, query: str, max_results: int = 15) -> List[Dict[str, Any]]:
        params = {
            "search_query": f"all:{query}",
            "start": 0,
            "max_results": max_results,
            "sortBy": "relevance",
        }
        try:
            async with httpx.AsyncClient(timeout=20.0) as client:
                resp = await client.get(self.BASE_URL, params=params)
                resp.raise_for_status()
                
            ns = {
                "atom": "http://www.w3.org/2005/Atom",
                "arxiv": "http://arxiv.org/schemas/atom",
            }
            root = ET.fromstring(resp.text)
            papers = []
            
            for entry in root.findall("atom:entry", ns):
                pid_raw = entry.findtext("atom:id", default="", namespaces=ns)
                pid = pid_raw.split("/abs/")[-1].replace("/", "")
                title = (entry.findtext("atom:title", default="", namespaces=ns) or "").strip().replace("\n", " ")
                abstract = (entry.findtext("atom:summary", default="", namespaces=ns) or "").strip().replace("\n", " ")
                
                authors = [
                    a.findtext("atom:name", default="", namespaces=ns)
                    for a in entry.findall("atom:author", ns)
                ]
                published = entry.findtext("atom:published", default="", namespaces=ns)
                year = published[:4] if published else "N/A"
                doi = entry.findtext("arxiv:doi", default="", namespaces=ns) or None
                
                # Check for PDF link
                pdf_url = f"https://arxiv.org/pdf/{pid}.pdf"
                
                papers.append({
                    "id": pid,
                    "title": title,
                    "abstract": abstract,
                    "authors": authors,
                    "year": year,
                    "doi": doi,
                    "url": f"https://arxiv.org/abs/{pid}",
                    "pdf_url": pdf_url,
                    "venue": "arXiv preprint",
                    "citation_count": 0,
                    "source": "arxiv"
                })
            return papers
        except Exception as e:
            logger.error(f"ArXiv search failed for query '{query}': {e}")
            return []
