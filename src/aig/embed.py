from __future__ import annotations
import json
import os
from typing import Iterable, List, Dict
import numpy as np
from sentence_transformers import SentenceTransformer
from .utils import hash_md5, normalize

class Embedder:
    def __init__(
        self,
        model_name: str = "sentence-transformers/all-MiniLM-L6-v2",
        cache_path: str | None = None,
    ):
        self.model = SentenceTransformer(model_name)
        self.cache_path = cache_path
        self._cache: Dict[str, List[float]] = {}
        if cache_path:
            if os.path.exists(cache_path):
                with open(cache_path, "r", encoding="utf-8") as f:
                    for line in f:
                        try:
                            rec = json.loads(line)
                            self._cache[rec["md5"]] = rec["vec"]
                        except Exception:
                            pass

    def embed(self, texts: List[str]) -> np.ndarray:
        md5s = [hash_md5(t) for t in texts]
        missing_idx = [i for i, m in enumerate(md5s) if m not in self._cache]
        if missing_idx:
            to_run = [texts[i] for i in missing_idx]
            vecs = self.model.encode(
                to_run, convert_to_numpy=True, show_progress_bar=False, normalize_embeddings=True
            )
            for idx, i in enumerate(missing_idx):
                self._cache[md5s[i]] = vecs[idx].tolist()
            if self.cache_path:
                with open(self.cache_path, "a", encoding="utf-8") as f:
                    for i in missing_idx:
                        f.write(json.dumps({"md5": md5s[i], "vec": self._cache[md5s[i]]}) + "\n")
        # Build array from cache
        out = np.array([self._cache[m] for m in md5s], dtype=np.float32)
        # Already normalized by model; ensure anyway
        norms = np.linalg.norm(out, axis=1, keepdims=True) + 1e-9
        out = out / norms
        return out