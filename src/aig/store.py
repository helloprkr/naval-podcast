from __future__ import annotations
from typing import List, Tuple, Optional
import numpy as np

class VectorStore:
    def __init__(self, use_faiss: bool = True):
        self.use_faiss = False
        self.index = None
        self.emb_dim = 0
        if use_faiss:
            try:
                import faiss  # type: ignore
                self.faiss = faiss
                self.use_faiss = True
            except Exception:
                self.faiss = None
        self.meta = None  # any metadata array aligning to vectors

    def build(self, X: np.ndarray, meta: Optional[object] = None):
        self.emb_dim = int(X.shape[1])
        self.meta = meta
        if self.use_faiss:
            index = self.faiss.IndexFlatIP(self.emb_dim)
            index.add(X.astype("float32"))
            self.index = index
        else:
            # sklearn fallback with cosine = dot over normalized vectors
            from sklearn.neighbors import NearestNeighbors
            self.index = NearestNeighbors(n_neighbors=10, metric="cosine").fit(X)

    def search(self, q: np.ndarray, k: int = 10) -> Tuple[np.ndarray, np.ndarray]:
        """
        q: (d,) or (n,d) normalized embeddings
        returns (indices, scores)
        """
        q = q.reshape(1, -1) if q.ndim == 1 else q
        if self.use_faiss:
            D, I = self.index.search(q.astype("float32"), k)
            return I[0], D[0]
        else:
            # sklearn returns distances; convert to cosine sim ~ 1 - dist
            D, I = self.index.kneighbors(q, n_neighbors=k, return_distance=True)
            sims = 1.0 - D[0]
            return I[0], sims