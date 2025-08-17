from __future__ import annotations
from dataclasses import dataclass
from typing import List, Dict, Tuple
import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from .utils import slugify_label, normalize

@dataclass
class IdeaState:
    ids: List[str]
    sums: List[np.ndarray]
    counts: List[int]

class IdeaInducer:
    """Greedy dedupe clustering with running mean centroids over normalized embeddings."""
    def __init__(self, threshold: float = 0.78, seed: int = 13):
        self.threshold = threshold
        self.state = IdeaState(ids=[], sums=[], counts=[])

    def _new_idea(self, first_emb: np.ndarray) -> int:
        self.state.sums.append(first_emb.astype(np.float32).copy())
        self.state.counts.append(1)
        idx = len(self.state.ids)
        self.state.ids.append(f"idea-{idx+1:05d}")  # temporary; will become slug later
        return idx

    def assign_all(self, embs: np.ndarray) -> List[int]:
        idea_idx: List[int] = []
        centroids = []  # cache for speed
        for i, e in enumerate(embs):
            if not self.state.sums:
                j = self._new_idea(e)
                idea_idx.append(j)
                centroids = [normalize(self.state.sums[0])]
                continue
            if len(centroids) != len(self.state.sums):
                centroids = [normalize(s) for s in self.state.sums]
            sims = cosine_similarity(e.reshape(1, -1), np.vstack(centroids))[0]
            j = int(np.argmax(sims))
            if sims[j] >= self.threshold:
                # update running sum & centroid
                self.state.sums[j] = self.state.sums[j] + e
                self.state.counts[j] += 1
                centroids[j] = normalize(self.state.sums[j])
                idea_idx.append(j)
            else:
                j = self._new_idea(e)
                centroids.append(normalize(self.state.sums[j]))
                idea_idx.append(j)
        return idea_idx

def tfidf_label_and_rep_quote(texts: List[str]) -> tuple[str, str]:
    """Return (label, representative_quote<=240)."""
    if not texts:
        return "idea", ""
    
    # Handle single document case
    if len(texts) == 1:
        # For single document, just extract the most common non-stopword bigram
        from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS
        text = texts[0].lower()
        words = text.split()
        # Filter stopwords and short words
        words = [w for w in words if w not in ENGLISH_STOP_WORDS and len(w) > 2]
        if len(words) >= 2:
            label = f"{words[0]} {words[1]}"
        elif words:
            label = words[0]
        else:
            label = "idea"
        rep = texts[0][:240].strip()
        return label, rep
    
    # Adjust max_df based on number of documents to avoid pruning all terms
    max_df_value = 0.8 if len(texts) > 5 else 1.0
    vec = TfidfVectorizer(ngram_range=(1, 3), min_df=1, max_df=max_df_value, stop_words="english")
    
    try:
        X = vec.fit_transform(texts)
    except ValueError:
        # If all texts are identical or have no valid terms after filtering,
        # fall back to simple first-word extraction
        first_text = texts[0].lower()
        words = [w for w in first_text.split() if len(w) > 2]
        label = words[0] if words else "idea"
        rep = texts[0][:240].strip()
        return label, rep
    # Label: top mean tf-idf ngram
    col_scores = np.asarray(X.mean(axis=0)).ravel()
    top_idx = int(col_scores.argmax())
    label = vec.get_feature_names_out()[top_idx]
    # Representative quote: sentence with highest L2 tf-idf norm
    row_scores = np.sqrt((X.power(2)).sum(axis=1)).A1
    rep = texts[int(row_scores.argmax())][:240]
    return label, rep

def induce_ideas(sent_df: pd.DataFrame, embs: np.ndarray, threshold: float) -> pd.DataFrame:
    inducer = IdeaInducer(threshold=threshold)
    idxs = inducer.assign_all(embs)
    out = sent_df.copy()
    out["idea_idx"] = idxs
    out["idea_tmp"] = [inducer.state.ids[i] for i in idxs]
    return out

def finalize_ideas(sent_df: pd.DataFrame, episodes_df: pd.DataFrame) -> Tuple[pd.DataFrame, pd.DataFrame]:
    rows = []
    ep_dates = {r["episode_id"]: r["date"] for _, r in episodes_df.iterrows()}
    for idea_id, g in sent_df.groupby("idea_tmp", sort=True):
        texts = g["text"].tolist()
        label, rep = tfidf_label_and_rep_quote(texts)
        label_slug = slugify_label(label)
        # Handle missing/invalid dates gracefully
        dates = []
        for e in set(g["episode_id"]):
            date = ep_dates.get(e, "")
            # Skip invalid dates
            if date and pd.notna(date) and not isinstance(date, float) and "?" not in str(date):
                dates.append(date)
        
        # Use min/max only on valid dates
        first_date = min(dates) if dates else ""
        last_date = max(dates) if dates else ""
        # stable slug with first sentence id hash (deterministic for same data)
        sid0 = int(g["sid"].iloc[0])
        idea_stable = f"{label_slug}-{sid0:08x}"
        rows.append(
            {
                "idea_id": idea_stable,
                "label": label,
                "rep_quote": rep,
                "episodes": "|".join(sorted(set(g["episode_id"]))),
                "first_seen": first_date,
                "last_seen": last_date,
            }
        )
        sent_df.loc[g.index, "idea_id"] = idea_stable
    ideas_df = pd.DataFrame(rows).sort_values("idea_id").reset_index(drop=True)
    return ideas_df, sent_df.drop(columns=["idea_tmp", "idea_idx"])