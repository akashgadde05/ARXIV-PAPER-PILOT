import re
import numpy as np
from typing import List, Dict, Any, Optional
from rank_bm25 import BM25Okapi
from .embeddings import DenseAcademicEmbeddingProvider

def tokenize(text: str) -> List[str]:
    return re.findall(r"\w+", text.lower())

class HybridRetriever:
    def __init__(self):
        self.chunks: List[Dict[str, Any]] = []
        self.corpus_tokens: List[List[str]] = []
        self.bm25: Optional[BM25Okapi] = None
        self.embedder = DenseAcademicEmbeddingProvider()
        self.chunk_embeddings: List[List[float]] = []

    def index_chunks(self, chunks: List[Dict[str, Any]]):
        if not chunks:
            return
        self.chunks = chunks
        corpus_texts = [c["chunk_text"] for c in chunks]
        self.corpus_tokens = [tokenize(t) for t in corpus_texts]
        self.bm25 = BM25Okapi(self.corpus_tokens) if self.corpus_tokens else None
        
        # Train & compute embeddings
        self.embedder.fit_corpus(corpus_texts)
        self.chunk_embeddings = self.embedder.embed_texts(corpus_texts)
        for i, c in enumerate(self.chunks):
            c["embedding"] = self.chunk_embeddings[i]

    def retrieve(
        self,
        query: str,
        top_k: int = 5,
        bm25_weight: float = 0.5,
        dense_weight: float = 0.5,
        section_filter: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        if not self.chunks or not self.bm25:
            return []

        query_tokens = tokenize(query)
        if not query_tokens:
            return []

        # 1. BM25 scoring
        bm25_scores = self.bm25.get_scores(query_tokens)
        max_bm25 = max(bm25_scores) if max(bm25_scores) > 0 else 1.0
        norm_bm25 = [s / max_bm25 for s in bm25_scores]

        # 2. Dense semantic similarity scoring
        q_emb = np.array(self.embedder.embed_query(query))
        dense_scores = []
        for emb in self.chunk_embeddings:
            e = np.array(emb)
            dot = np.dot(q_emb, e)
            dense_scores.append(float(dot))
        max_dense = max(dense_scores) if max(dense_scores) > 0 else 1.0
        norm_dense = [max(0.0, s / max_dense) for s in dense_scores]

        # 3. Reciprocal Rank Fusion (RRF) & Linear Hybrid Combined Score
        scored_results = []
        for idx, chunk in enumerate(self.chunks):
            if section_filter and chunk.get("section") != section_filter:
                continue

            hybrid_score = (bm25_weight * norm_bm25[idx]) + (dense_weight * norm_dense[idx])
            scored_results.append({
                "chunk": chunk,
                "score": float(hybrid_score),
                "bm25_score": float(norm_bm25[idx]),
                "dense_score": float(norm_dense[idx]),
            })

        scored_results.sort(key=lambda x: x["score"], reverse=True)
        return scored_results[:top_k]
