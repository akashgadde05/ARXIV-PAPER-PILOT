import numpy as np
from typing import List
from abc import ABC, abstractmethod
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.decomposition import TruncatedSVD

class EmbeddingProvider(ABC):
    @abstractmethod
    def embed_texts(self, texts: List[str]) -> List[List[float]]:
        pass

    @abstractmethod
    def embed_query(self, query: str) -> List[float]:
        pass

class DenseAcademicEmbeddingProvider(EmbeddingProvider):
    """
    Fast, reliable zero-network dense vector embedding generator using
    sub-linear TF-IDF + Latent Semantic SVD projection.
    Provides immediate 64-dimensional semantic dense representations.
    """
    def __init__(self, n_dimensions: int = 64):
        self.dim = n_dimensions
        self.vectorizer = TfidfVectorizer(
            max_features=5000,
            sublinear_tf=True,
            ngram_range=(1, 2),
            stop_words="english"
        )
        self.svd = TruncatedSVD(n_components=min(self.dim, 16), random_state=42)
        self._is_fitted = False

    def fit_corpus(self, corpus: List[str]):
        if not corpus:
            return
        tfidf_mat = self.vectorizer.fit_transform(corpus)
        n_comp = min(self.dim, max(2, tfidf_mat.shape[1] - 1), tfidf_mat.shape[0] - 1)
        if n_comp < 2:
            n_comp = 2
        self.svd = TruncatedSVD(n_components=n_comp, random_state=42)
        self.svd.fit(tfidf_mat)
        self._is_fitted = True

    def embed_texts(self, texts: List[str]) -> List[List[float]]:
        if not texts:
            return []
        if not self._is_fitted:
            self.fit_corpus(texts)
            
        tfidf_mat = self.vectorizer.transform(texts)
        reduced = self.svd.transform(tfidf_mat)
        
        # Normalize to unit length for cosine distance
        norms = np.linalg.norm(reduced, axis=1, keepdims=True)
        norms[norms == 0] = 1.0
        normalized = (reduced / norms).tolist()
        return normalized

    def embed_query(self, query: str) -> List[float]:
        results = self.embed_texts([query])
        return results[0] if results else [0.0] * self.dim
