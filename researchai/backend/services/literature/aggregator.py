import asyncio
import re
from typing import List, Dict, Any, Optional
from difflib import SequenceMatcher
from .arxiv_client import ArxivClient
from .semantic_scholar import SemanticScholarClient
from .crossref import CrossrefClient

def clean_title(title: str) -> str:
    cleaned = re.sub(r"[^\w\s]", "", title.lower())
    return " ".join(cleaned.split())

def are_similar_titles(title_a: str, title_b: str, threshold: float = 0.85) -> bool:
    clean_a = clean_title(title_a)
    clean_b = clean_title(title_b)
    if clean_a == clean_b:
        return True
    ratio = SequenceMatcher(None, clean_a, clean_b).ratio()
    return ratio >= threshold

class LiteratureAggregator:
    def __init__(self):
        self.arxiv = ArxivClient()
        self.s2 = SemanticScholarClient()
        self.crossref = CrossrefClient()

    async def search_all(
        self,
        query: str,
        max_per_source: int = 10,
        min_year: Optional[int] = None
    ) -> List[Dict[str, Any]]:
        # Run across sources concurrently
        results = await asyncio.gather(
            self.arxiv.search(query, max_results=max_per_source),
            self.s2.search(query, limit=max_per_source),
            self.crossref.search(query, rows=max_per_source),
            return_exceptions=True
        )

        all_papers: List[Dict[str, Any]] = []
        for res in results:
            if isinstance(res, list):
                all_papers.extend(res)

        # Deduplicate papers based on DOI, URL, or Title similarity
        unique_papers: List[Dict[str, Any]] = []
        seen_identifiers = set()

        for paper in all_papers:
            # Check explicit ID / DOI match
            doi = paper.get("doi")
            pid = paper.get("id")
            if doi and doi in seen_identifiers:
                continue
            if pid and pid in seen_identifiers:
                continue

            # Check title similarity against existing unique papers
            is_duplicate = False
            for existing in unique_papers:
                if are_similar_titles(paper["title"], existing["title"]):
                    # Merge metadata (e.g. keep citation count if higher, keep pdf_url)
                    if paper.get("citation_count", 0) > existing.get("citation_count", 0):
                        existing["citation_count"] = paper["citation_count"]
                    if not existing.get("pdf_url") and paper.get("pdf_url"):
                        existing["pdf_url"] = paper["pdf_url"]
                    if not existing.get("doi") and paper.get("doi"):
                        existing["doi"] = paper["doi"]
                    is_duplicate = True
                    break

            if not is_duplicate:
                if doi:
                    seen_identifiers.add(doi)
                if pid:
                    seen_identifiers.add(pid)
                unique_papers.append(paper)

        # Apply year filter if requested
        if min_year:
            filtered = []
            for p in unique_papers:
                yr_str = p.get("year", "")
                if yr_str.isdigit() and int(yr_str) >= min_year:
                    filtered.append(p)
                elif not yr_str.isdigit():
                    filtered.append(p)
            unique_papers = filtered

        # Sort by combination of citations, recency, and presence of abstract
        def score_paper(p: Dict[str, Any]) -> float:
            score = 1.0
            if p.get("abstract"):
                score += 2.0
            c_count = p.get("citation_count", 0)
            score += min(float(c_count) * 0.05, 5.0)
            if p.get("pdf_url"):
                score += 1.0
            return score

        unique_papers.sort(key=score_paper, reverse=True)
        return unique_papers
