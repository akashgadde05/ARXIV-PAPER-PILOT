from fastapi import APIRouter, Request
from pydantic import BaseModel
from typing import List, Optional
import httpx, xml.etree.ElementTree as ET, asyncio
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.decomposition import LatentDirichletAllocation
from sklearn.metrics.pairwise import cosine_similarity
import numpy as np
from db import save_history

router = APIRouter()
NS = "http://www.w3.org/2005/Atom"

class GapRequest(BaseModel):
    paper_ids: List[str]
    topic: Optional[str] = "research"
    abstracts: Optional[List[str]] = None  # pass directly to skip re-fetching

async def fetch_abstract(client: httpx.AsyncClient, paper_id: str) -> str:
    try:
        r = await client.get(
            f"https://export.arxiv.org/api/query?id_list={paper_id}",
            timeout=12
        )
        root = ET.fromstring(r.text)
        entry = root.find(f"{{{NS}}}entry")
        if entry is None:
            return ""
        summary = entry.find(f"{{{NS}}}summary")
        return summary.text.strip() if summary is not None else ""
    except Exception:
        return ""

@router.post("/analyze")
async def analyze_gaps(req: GapRequest, request: Request):
    # Use provided abstracts or batch-fetch from arXiv
    if req.abstracts and len(req.abstracts) >= 2:
        abstracts = req.abstracts[:15]
    else:
        async with httpx.AsyncClient() as client:
            tasks = [fetch_abstract(client, pid) for pid in req.paper_ids[:15]]
            results = await asyncio.gather(*tasks)
        abstracts = [a for a in results if a]

    if len(abstracts) < 2:
        return {
            "gaps": ["Not enough paper content to analyse. Ensure your arXiv IDs are valid."],
            "clusters": []
        }

    topic = req.topic or "research"

    # TF-IDF
    tfidf = TfidfVectorizer(max_features=600, stop_words="english", ngram_range=(1, 2))
    tfidf_matrix = tfidf.fit_transform(abstracts)
    feature_names = tfidf.get_feature_names_out()

    # LDA topic clusters
    n_topics = min(4, len(abstracts))
    lda = LatentDirichletAllocation(n_components=n_topics, random_state=42, max_iter=15)
    lda.fit(tfidf_matrix)

    clusters = []
    for comp in lda.components_:
        top_words = [feature_names[i] for i in comp.argsort()[-6:][::-1]]
        # filter single-char and numeric tokens
        top_words = [w for w in top_words if len(w) > 2 and not w.isdigit()]
        clusters.append(top_words[:6])

    # Cosine similarity — find under-explored areas
    sim_matrix = cosine_similarity(tfidf_matrix)
    avg_sim = sim_matrix.mean(axis=1)
    n_gaps = min(5, len(abstracts))
    low_sim_idx = np.argsort(avg_sim)[:n_gaps]

    topic_words = set(topic.lower().split())
    gaps = []
    for idx in low_sim_idx:
        row = tfidf_matrix[idx].toarray()[0]
        top_idx = row.argsort()[-8:][::-1]
        words = [feature_names[i] for i in top_idx
                 if feature_names[i] not in topic_words and len(feature_names[i]) > 3]
        if words:
            gaps.append(
                f"Limited research on {', '.join(words[:3])} within the scope of {topic}"
            )

    # Fallback: derive gaps from cluster keywords not in other clusters
    if not gaps:
        all_words = [w for c in clusters for w in c]
        for i, cluster in enumerate(clusters):
            unique = [w for w in cluster if all_words.count(w) == 1]
            if unique:
                gaps.append(f"Under-explored intersection of {', '.join(unique[:2])} and {topic}")

    if not gaps:
        gaps = [f"Cross-domain synthesis gap in {topic} — existing studies lack unified frameworks"]

    user_id = request.headers.get("X-User-Id")
    if user_id:
        await save_history(user_id, "gap", topic,
                           f"Identified {len(gaps)} gaps across {len(abstracts)} papers")

    return {"gaps": gaps, "clusters": clusters}
