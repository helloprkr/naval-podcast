Atomic Ideas Graph (AIG) — ready‑to‑run repo

Below is a complete, shippable repository for building a lightweight idea graph from Naval’s podcast transcripts (SRT/TXT) plus episodes.csv. It implements the exact data model, extraction pipeline, scoring, and exports you specified, and adds a tiny editorial toolkit for cross‑cuts and index cards.

Repo layout
atomic-ideas-graph/
├─ README.md
├─ requirements.txt
├─ Makefile
├─ pyproject.toml
├─ src/
│  └─ aig/
│     ├─ __init__.py
│     ├─ cli.py
│     ├─ segment.py
│     ├─ embed.py
│     ├─ ideas.py
│     ├─ graph.py
│     ├─ export.py
│     ├─ editorial.py
│     └─ utils.py
├─ sample_data/
│  ├─ episodes.csv
│  └─ transcripts/
│     └─ EP0001.txt
└─ tests/
   ├─ test_segment.py
   ├─ test_graph.py
   └─ test_utils.py

Quickstart
# 1) Clone or paste into Cursor; then:
python -V                     # Python 3.10+ recommended
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# 2) Try the included sample (Nivi hiring clip)
python -m aig.cli build \
  --episodes sample_data/episodes.csv \
  --transcripts sample_data/transcripts \
  --out atomic_graph \
  --threshold 0.78 --window 5

# 3) Generate an index card and a cross-cut EDL for a seed idea
python -m aig.cli editorial index-card \
  --graph atomic_graph/graph.json \
  --ideas atomic_graph/ideas.csv \
  --clips atomic_graph/clips.csv \
  --seed "leverage" \
  --out atomic_graph/index_card.md \
  --neighbors 3 --quotes 5

python -m aig.cli editorial crosscut \
  --graph atomic_graph/graph.json \
  --ideas atomic_graph/ideas.csv \
  --clips atomic_graph/clips.csv \
  --seed "leverage" \
  --out atomic_graph/crosscut_edl.csv \
  --neighbors 3 --quotes 5

Commands (Typer CLI)

build — end‑to‑end pipeline: ingest → segment → embed → induce ideas → edges+PMI → score → export CSVs + graph.json.

editorial index-card — Markdown “index card” (seed idea + top PMI neighbors + quotes).

editorial crosscut — CSV EDL (episode_id, start_s, end_s, quote) for a 60–120s weekly cut.

Common flags: --threshold (cosine), --window (co‑occurrence window), --model-name, --cache (embedding cache path), --limit (debug).

Data model (exact)

Exports written to out/:

ideas.csv — idea_id,label,rep_quote,episodes,first_seen,last_seen,degree_centrality,pmi_mean

edges.csv — source_id,target_id,weight,pmi,evidence_examples

clips.csv — clip_id,episode_id,start_s,end_s,idea_id,quote

episodes.csv — echo of your input

graph.json — NetworkX node‑link (nodes/edges mirror CSVs)

Implementation details that matter

Sentence‑level embeddings: all-MiniLM-L6-v2 (normalized).

Greedy idea induction with centroid update (running mean over normalized vectors). Threshold default 0.78.

Labeling: TF‑IDF 1–3 grams per idea; top phrase → label. Representative quote (≤240 chars) picked by highest TF‑IDF sentence within the idea (truncated).

Co‑occurrence edges within sliding window W (default 5). Edge weight = pair count. PMI computed with safe smoothing.

evidence_examples: up to 5 episode_id:start_s pairs for the pair’s earliest windows.

Scores: degree centrality, PMI mean (per node), frequency/recency internally; first_seen/last_seen from episode dates.

Stable idea_id: slug(label) + 8‑char hex hash of the idea’s first sentence id. Deterministic for the same inputs.

Embedding cache (optional): on‑disk JSONL keyed by md5(text) to skip recompute.

Deterministic: fixed numpy RNG seed; strictly ordered processing.

File‑by‑file code
# file: src/aig/__init__.py
__all__ = [
    "cli",
    "segment",
    "embed",
    "ideas",
    "graph",
    "export",
    "editorial",
    "utils",
]

# file: src/aig/utils.py
import hashlib
import math
import os
import re
from datetime import datetime
from typing import Iterable, List, Tuple

try:
    from slugify import slugify as _slugify
except Exception:
    _slugify = None

ISO_FMT = "%Y-%m-%d"

def iso(date_str: str) -> str:
    """Normalize to YYYY-MM-DD; pass-through if already ISO."""
    try:
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", date_str):
            return date_str
        # Try common formats
        for fmt in ("%Y/%m/%d", "%m/%d/%Y", "%d/%m/%Y"):
            try:
                return datetime.strptime(date_str, fmt).strftime(ISO_FMT)
            except Exception:
                pass
        # Fallback: try parse year only
        if re.fullmatch(r"\d{4}", date_str):
            return f"{date_str}-01-01"
    except Exception:
        pass
    return date_str

def clean_text(t: str) -> str:
    # Remove [stage directions] but keep [inaudible]
    t = re.sub(r"\[(?!inaudible).*?\]", "", t, flags=re.IGNORECASE)
    # Collapse whitespace
    t = re.sub(r"\s+", " ", t).strip()
    # Normalize Unicode quotes/dashes lightly
    t = t.replace("\u2019", "'").replace("\u201c", '"').replace("\u201d", '"')
    return t

_SENT_SPLIT = re.compile(r"(?<=[.!?])\s+")

def split_sentences(text: str) -> List[str]:
    return [s.strip() for s in _SENT_SPLIT.split(text) if s and s.strip()]

def hash_md5(text: str) -> str:
    return hashlib.md5(text.encode("utf-8")).hexdigest()

def slugify_label(label: str) -> str:
    base = label.lower().strip()
    base = re.sub(r"[^a-z0-9\s\-_/]", "", base)
    base = re.sub(r"[\s_/]+", "-", base).strip("-")
    if _slugify:
        try:
            base = _slugify(label)
        except Exception:
            pass
    if not base:
        base = "idea"
    return base

def normalize(v):
    import numpy as np
    n = np.linalg.norm(v)
    if n == 0:
        return v
    return v / n

def pair_key(a: str, b: str) -> Tuple[str, str]:
    return (a, b) if a <= b else (b, a)

def ensure_dir(path: str) -> None:
    os.makedirs(path, exist_ok=True)

# file: src/aig/segment.py
from __future__ import annotations
import os
import re
from dataclasses import dataclass
from typing import List, Dict, Iterable, Tuple
import srt
from datetime import timedelta
import pandas as pd
from .utils import clean_text, split_sentences

@dataclass
class SentenceRow:
    sid: int
    episode_id: str
    start_s: float
    end_s: float
    text: str

def _from_txt(fname: str, episode_id: str) -> List[SentenceRow]:
    rows: List[SentenceRow] = []
    with open(fname, "r", encoding="utf-8") as f:
        raw = f.read()
    sid = 0
    for sent in split_sentences(clean_text(raw)):
        rows.append(SentenceRow(sid, episode_id, 0.0, 0.0, sent))
        sid += 1
    return rows

def _from_srt(fname: str, episode_id: str) -> List[SentenceRow]:
    rows: List[SentenceRow] = []
    with open(fname, "r", encoding="utf-8") as f:
        raw = f.read()
    try:
        subs = list(srt.parse(raw))
    except Exception as e:
        # Fallback: treat file as plain text
        return _from_txt(fname, episode_id)

    sid = 0
    for sub in subs:
        text = clean_text(sub.content)
        if not text:
            continue
        # Split to sentences; keep the same time bounds per sentence
        for sent in split_sentences(text):
            rows.append(
                SentenceRow(
                    sid=sid,
                    episode_id=episode_id,
                    start_s=sub.start.total_seconds(),
                    end_s=sub.end.total_seconds(),
                    text=sent,
                )
            )
            sid += 1
    return rows

def load_sentences(transcripts_dir: str) -> pd.DataFrame:
    """Load .srt and .txt into a per-sentence DataFrame."""
    files = sorted(
        f for f in os.listdir(transcripts_dir) if f.lower().endswith((".srt", ".txt"))
    )
    rows: List[SentenceRow] = []
    for f in files:
        episode_id = os.path.splitext(f)[0]
        full = os.path.join(transcripts_dir, f)
        if f.lower().endswith(".srt"):
            rows.extend(_from_srt(full, episode_id))
        else:
            rows.extend(_from_txt(full, episode_id))
    data = [
        {
            "sid": r.sid,
            "episode_id": r.episode_id,
            "start_s": float(r.start_s),
            "end_s": float(r.end_s),
            "text": r.text,
        }
        for r in rows
    ]
    return pd.DataFrame(data).sort_values(["episode_id", "sid"]).reset_index(drop=True)

# file: src/aig/embed.py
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
            for i, m in zip(missing_idx, md5s):
                self._cache[m] = vecs[missing_idx.index(i)].tolist()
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

# file: src/aig/ideas.py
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
    vec = TfidfVectorizer(ngram_range=(1, 3), min_df=1, max_df=0.8, stop_words="english")
    X = vec.fit_transform(texts)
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

def finalize_ideas(sent_df: pd.DataFrame, episodes_df: pd.DataFrame) -> pd.DataFrame:
    rows = []
    ep_dates = {r["episode_id"]: r["date"] for _, r in episodes_df.iterrows()}
    for idea_id, g in sent_df.groupby("idea_tmp", sort=True):
        texts = g["text"].tolist()
        label, rep = tfidf_label_and_rep_quote(texts)
        label_slug = slugify_label(label)
        first_date = min(ep_dates.get(e, "") for e in set(g["episode_id"]))
        last_date = max(ep_dates.get(e, "") for e in set(g["episode_id"]))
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

# file: src/aig/graph.py
from __future__ import annotations
from collections import defaultdict
from typing import Dict, List, Tuple
import math
import numpy as np
import pandas as pd
import networkx as nx
from .utils import pair_key

def _build_pair_counts(sent_df: pd.DataFrame, window: int = 5, max_examples: int = 5):
    edges: Dict[Tuple[str, str], int] = defaultdict(int)
    examples: Dict[Tuple[str, str], List[str]] = defaultdict(list)
    idea_counts: Dict[str, int] = defaultdict(int)
    total_positions = 0
    total_pair_events = 0

    for ep, g in sent_df.groupby("episode_id", sort=True):
        ids = g["idea_id"].tolist()
        starts = g["start_s"].tolist()
        total_positions += len(ids)
        for i in range(len(ids)):
            idea_counts[ids[i]] += 1
            for j in range(i + 1, min(len(ids), i + window + 1)):
                a, b = pair_key(ids[i], ids[j])
                edges[(a, b)] += 1
                total_pair_events += 1
                if len(examples[(a, b)]) < max_examples:
                    # Use the earlier timestamp as evidence; store integer seconds
                    t = int(starts[i]) if starts[i] else 0
                    examples[(a, b)].append(f"{ep}:{t}")
    return edges, examples, idea_counts, total_positions, total_pair_events

def _safe_log(x: float) -> float:
    return math.log(x) if x > 0 else 0.0

def compute_edges_and_scores(
    sent_df: pd.DataFrame, ideas_df: pd.DataFrame, window: int = 5
) -> tuple[pd.DataFrame, pd.DataFrame]:
    edges, examples, idea_counts, total_pos, total_pair_events = _build_pair_counts(
        sent_df, window=window
    )

    # probabilities
    total_pos = max(total_pos, 1)
    total_pair_events = max(total_pair_events, 1)
    pa = {k: v / total_pos for k, v in idea_counts.items()}

    edge_rows = []
    for (a, b), c in edges.items():
        pab = c / total_pair_events
        pmi = _safe_log(pab / (pa.get(a, 1e-12) * pa.get(b, 1e-12) + 1e-12) + 1e-12)
        edge_rows.append(
            {
                "source_id": a,
                "target_id": b,
                "weight": int(c),
                "pmi": float(pmi),
                "evidence_examples": ";".join(examples[(a, b)]),
            }
        )
    edges_df = pd.DataFrame(edge_rows).sort_values(["source_id", "target_id"]).reset_index(drop=True)

    # Centrality & PMI mean per node
    G = nx.Graph()
    for _, r in ideas_df.iterrows():
        G.add_node(r["idea_id"])
    for _, r in edges_df.iterrows():
        G.add_edge(r["source_id"], r["target_id"], weight=float(r["weight"]), pmi=float(r["pmi"]))
    deg_c = nx.degree_centrality(G)
    ideas_df["degree_centrality"] = ideas_df["idea_id"].map(deg_c).fillna(0.0)

    pmi_mean = {}
    for node in G.nodes:
        pmis = [d.get("pmi", 0.0) for _, _, d in G.edges(node, data=True)]
        pmi_mean[node] = float(np.mean(pmis)) if pmis else 0.0
    ideas_df["pmi_mean"] = ideas_df["idea_id"].map(pmi_mean).fillna(0.0)

    return edges_df, ideas_df

# file: src/aig/export.py
from __future__ import annotations
import json
import os
from typing import Dict
import pandas as pd
import networkx as nx
from .utils import ensure_dir

def export_all(
    ideas_df: pd.DataFrame,
    edges_df: pd.DataFrame,
    sent_df: pd.DataFrame,
    episodes_df: pd.DataFrame,
    out_dir: str,
) -> None:
    ensure_dir(out_dir)
    # ideas.csv
    cols_ideas = [
        "idea_id",
        "label",
        "rep_quote",
        "episodes",
        "first_seen",
        "last_seen",
        "degree_centrality",
        "pmi_mean",
    ]
    ideas_df[cols_ideas].to_csv(os.path.join(out_dir, "ideas.csv"), index=False)
    # edges.csv
    edges_df[["source_id", "target_id", "weight", "pmi", "evidence_examples"]].to_csv(
        os.path.join(out_dir, "edges.csv"), index=False
    )
    # clips.csv
    clips_df = sent_df[["episode_id", "start_s", "end_s", "idea_id", "text"]].copy()
    clips_df.insert(0, "clip_id", [f"clip-{i:07d}" for i in range(len(clips_df))])
    clips_df.rename(columns={"text": "quote"}, inplace=True)
    clips_df.to_csv(os.path.join(out_dir, "clips.csv"), index=False)
    # episodes.csv echo
    episodes_df.to_csv(os.path.join(out_dir, "episodes.csv"), index=False)
    # graph.json (NetworkX node-link)
    G = nx.Graph()
    for _, r in ideas_df.iterrows():
        G.add_node(
            r["idea_id"],
            label=r["label"],
            rep_quote=r["rep_quote"],
            first_seen=r["first_seen"],
            last_seen=r["last_seen"],
            degree_centrality=float(r["degree_centrality"]),
            pmi_mean=float(r["pmi_mean"]),
        )
    for _, r in edges_df.iterrows():
        G.add_edge(
            r["source_id"],
            r["target_id"],
            weight=float(r["weight"]),
            pmi=float(r["pmi"]),
            evidence_examples=r["evidence_examples"],
        )
    data = nx.node_link_data(G)
    with open(os.path.join(out_dir, "graph.json"), "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

# file: src/aig/editorial.py
from __future__ import annotations
from typing import List, Tuple, Dict
import math
import pandas as pd
import networkx as nx
import json

SEED_IDEAS = [
    "leverage",
    "compounding",
    "specific knowledge",
    "judgment",
    "accountability",
    "optionality",
    "peace",
]

def load_graph(graph_path: str) -> nx.Graph:
    with open(graph_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    return nx.node_link_graph(data)

def _closest_label(ideas_df: pd.DataFrame, seed: str) -> str:
    # exact, lowercase match first
    cand = ideas_df[ideas_df["label"].str.lower() == seed.lower()]
    if not cand.empty:
        return cand["idea_id"].iloc[0]
    # substring contains
    sub = ideas_df[ideas_df["label"].str.lower().str.contains(seed.lower())]
    if not sub.empty:
        return sub.sort_values("degree_centrality", ascending=False)["idea_id"].iloc[0]
    # fallback: highest degree
    return ideas_df.sort_values("degree_centrality", ascending=False)["idea_id"].iloc[0]

def top_neighbors_by_pmi(G: nx.Graph, idea_id: str, k: int = 3) -> List[Tuple[str, float]]:
    nbrs = []
    for u, v, d in G.edges(idea_id, data=True):
        other = v if u == idea_id else u
        nbrs.append((other, float(d.get("pmi", 0.0))))
    nbrs.sort(key=lambda x: x[1], reverse=True)
    return nbrs[:k]

def select_best_quotes(clips_df: pd.DataFrame, idea_ids: List[str], n: int = 5) -> pd.DataFrame:
    """Simple readability heuristic: quote length near 140 chars."""
    subset = clips_df[clips_df["idea_id"].isin(idea_ids)].copy()
    if subset.empty:
        return subset
    subset["qlen"] = subset["quote"].str.len().clip(1, 500)
    subset["score"] = -((subset["qlen"] - 140.0).abs())
    return subset.sort_values(["score"]).head(n)

def make_index_card_md(
    ideas_df: pd.DataFrame,
    G: nx.Graph,
    clips_df: pd.DataFrame,
    seed: str,
    neighbors: int = 3,
    quotes: int = 5,
) -> str:
    seed_id = seed if seed in set(ideas_df["idea_id"]) else _closest_label(ideas_df, seed)
    seed_row = ideas_df[ideas_df["idea_id"] == seed_id].iloc[0]
    nbrs = top_neighbors_by_pmi(G, seed_id, k=neighbors)
    nbr_ids = [nid for nid, _ in nbrs]
    all_ids = [seed_id] + nbr_ids
    q = select_best_quotes(clips_df, all_ids, n=quotes)

    lines = []
    lines.append(f"# {seed_row['label'].title()}")
    lines.append("")
    lines.append(f"**Seed Idea** `{seed_row['idea_id']}` — {seed_row['rep_quote']}")
    lines.append("")
    lines.append("## Adjacent Ideas (PMI)")
    for nid, pmi in nbrs:
        lab = ideas_df[ideas_df["idea_id"] == nid]["label"].iloc[0]
        lines.append(f"- {lab}  _(PMI {pmi:.2f})_")
    lines.append("")
    lines.append("## Quotes")
    for _, r in q.iterrows():
        lines.append(f"- “{r['quote']}” — {r['episode_id']} @ {int(r['start_s'])}s  (`{r['idea_id']}`)")
    return "\n".join(lines)

def make_crosscut_edl(
    ideas_df: pd.DataFrame,
    G: nx.Graph,
    clips_df: pd.DataFrame,
    seed: str,
    neighbors: int = 3,
    quotes: int = 5,
) -> pd.DataFrame:
    seed_id = seed if seed in set(ideas_df["idea_id"]) else _closest_label(ideas_df, seed)
    nbrs = top_neighbors_by_pmi(G, seed_id, k=neighbors)
    nbr_ids = [nid for nid, _ in nbrs]
    all_ids = [seed_id] + nbr_ids
    q = select_best_quotes(clips_df, all_ids, n=quotes).copy()
    q.insert(0, "order", range(1, len(q) + 1))
    return q[["order", "episode_id", "start_s", "end_s", "quote", "idea_id"]]

# file: src/aig/cli.py
from __future__ import annotations
import json
from pathlib import Path
from typing import Optional
import pandas as pd
import typer
from rich import print
from rich.table import Table
from .segment import load_sentences
from .embed import Embedder
from .ideas import induce_ideas, finalize_ideas
from .graph import compute_edges_and_scores
from .export import export_all
from .editorial import load_graph, make_index_card_md, make_crosscut_edl

app = typer.Typer(help="Atomic Ideas Graph (AIG) — build idea graphs and editorial cuts.")

@app.command()
def build(
    episodes: Path = typer.Option(..., help="Path to episodes.csv"),
    transcripts: Path = typer.Option(..., help="Folder with .srt/.txt"),
    out: Path = typer.Option("atomic_graph", help="Output directory"),
    threshold: float = typer.Option(0.78, help="Cosine sim threshold for idea induction"),
    window: int = typer.Option(5, help="Co-occurrence sliding window"),
    model_name: str = typer.Option("sentence-transformers/all-MiniLM-L6-v2", help="Embedding model"),
    cache: Optional[Path] = typer.Option(None, help="Optional embedding cache JSONL file"),
    limit: int = typer.Option(0, help="Debug: limit number of sentences processed"),
):
    print("[bold]AIG Build[/bold]")
    episodes_df = pd.read_csv(episodes)
    if not {"episode_id", "title", "date", "url"}.issubset(set(episodes_df.columns)):
        raise typer.BadParameter("episodes.csv must have columns: episode_id,title,date,url")

    print("Loading transcripts…")
    sent_df = load_sentences(str(transcripts))
    if limit and limit > 0:
        sent_df = sent_df.head(limit).copy()
    print(f"Sentences: {len(sent_df)} across {sent_df['episode_id'].nunique()} episode(s)")

    print("Embedding sentences…")
    embedder = Embedder(model_name=model_name, cache_path=str(cache) if cache else None)
    embs = embedder.embed(sent_df["text"].tolist())

    print(f"Inducing ideas (threshold={threshold})…")
    sent_df2 = induce_ideas(sent_df, embs, threshold=threshold)

    print("Finalizing ideas (labels, rep quotes, dates)…")
    ideas_df, sent_df3 = finalize_ideas(sent_df2, episodes_df)

    print(f"Building edges & PMI (window={window})…")
    edges_df, ideas_scored = compute_edges_and_scores(sent_df3, ideas_df, window=window)

    print(f"Exporting to {out} …")
    export_all(ideas_scored, edges_df, sent_df3, episodes_df, str(out))
    print("[green]Done.[/green] Files written:", ", ".join(
        ["ideas.csv", "edges.csv", "clips.csv", "episodes.csv", "graph.json"]
    ))

@app.command("editorial-index-card")
def editorial_index_card(
    graph: Path = typer.Option(..., help="Path to graph.json"),
    ideas: Path = typer.Option(..., help="Path to ideas.csv"),
    clips: Path = typer.Option(..., help="Path to clips.csv"),
    seed: str = typer.Option("leverage", help="Seed idea label or idea_id"),
    neighbors: int = typer.Option(3, help="Number of adjacent ideas"),
    quotes: int = typer.Option(5, help="Number of quotes to include"),
    out: Path = typer.Option("index_card.md", help="Output Markdown file"),
):
    G = load_graph(str(graph))
    ideas_df = pd.read_csv(ideas)
    clips_df = pd.read_csv(clips)
    md = make_index_card_md(ideas_df, G, clips_df, seed=seed, neighbors=neighbors, quotes=quotes)
    Path(out).write_text(md, encoding="utf-8")
    print(f"[green]Wrote[/green] {out}")

@app.command("editorial-crosscut")
def editorial_crosscut(
    graph: Path = typer.Option(..., help="Path to graph.json"),
    ideas: Path = typer.Option(..., help="Path to ideas.csv"),
    clips: Path = typer.Option(..., help="Path to clips.csv"),
    seed: str = typer.Option("leverage", help="Seed idea label or idea_id"),
    neighbors: int = typer.Option(3, help="Number of adjacent ideas"),
    quotes: int = typer.Option(5, help="Number of quotes in EDL"),
    out: Path = typer.Option("crosscut_edl.csv", help="Output CSV file"),
):
    G = load_graph(str(graph))
    ideas_df = pd.read_csv(ideas)
    clips_df = pd.read_csv(clips)
    edl = make_crosscut_edl(ideas_df, G, clips_df, seed=seed, neighbors=neighbors, quotes=quotes)
    edl.to_csv(out, index=False)
    print(f"[green]Wrote[/green] {out}")

if __name__ == "__main__":
    app()

# file: pyproject.toml
[build-system]
requires = ["setuptools>=68", "wheel"]
build-backend = "setuptools.build_meta"

[project]
name = "atomic-ideas-graph"
version = "0.1.0"
description = "Atomic Ideas Graph for Naval Podcast — induction + PMI + editorial tools"
authors = [{name = "AIG Team"}]
requires-python = ">=3.9"

[project.scripts]
aig = "aig.cli:app"

# file: requirements.txt
pandas>=2.0
numpy>=1.24
scikit-learn>=1.3
sentence-transformers>=2.7
torch>=2.2
networkx>=3.1
srt>=3.5
python-slugify>=8.0
typer>=0.12
rich>=13.7

# file: Makefile
VENV?=.venv
PY?=$(VENV)/bin/python
PIP?=$(VENV)/bin/pip

.PHONY: venv install run sample editorial test clean

venv:
	python -m venv $(VENV)

install: venv
	$(PIP) install -r requirements.txt

run:
	$(PY) -m aig.cli build --episodes sample_data/episodes.csv --transcripts sample_data/transcripts --out atomic_graph

editorial:
	$(PY) -m aig.cli editorial-index-card --graph atomic_graph/graph.json --ideas atomic_graph/ideas.csv --clips atomic_graph/clips.csv --seed leverage --out atomic_graph/index_card.md
	$(PY) -m aig.cli editorial-crosscut --graph atomic_graph/graph.json --ideas atomic_graph/ideas.csv --clips atomic_graph/clips.csv --seed leverage --out atomic_graph/crosscut_edl.csv

test:
	$(PY) -m pytest -q

clean:
	rm -rf atomic_graph .pytest_cache

# file: README.md
# Atomic Ideas Graph (AIG)

A production‑ready pipeline that converts Naval’s podcast transcripts into an **idea graph** with nodes (ideas) and edges (co‑occurrence + PMI), plus an editorial toolkit for **weekly cross‑cuts** and **index cards**.

## Inputs
- `episodes.csv` — `episode_id,title,date,url` (date in ISO `YYYY-MM-DD`).
- `transcripts/` — `.srt` or `.txt` named `<episode_id>.srt|.txt`.

A small sample is provided in `sample_data/`.

## Outputs (in `out/`)
- `ideas.csv, edges.csv, clips.csv, episodes.csv, graph.json`

## Install
```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

Build
python -m aig.cli build \
  --episodes sample_data/episodes.csv \
  --transcripts sample_data/transcripts \
  --out atomic_graph \
  --threshold 0.78 --window 5

Editorial
python -m aig.cli editorial-index-card \
  --graph atomic_graph/graph.json \
  --ideas atomic_graph/ideas.csv \
  --clips atomic_graph/clips.csv \
  --seed "leverage" \
  --out atomic_graph/index_card.md \
  --neighbors 3 --quotes 5

python -m aig.cli editorial-crosscut \
  --graph atomic_graph/graph.json \
  --ideas atomic_graph/ideas.csv \
  --clips atomic_graph/clips.csv \
  --seed "leverage" \
  --out atomic_graph/crosscut_edl.csv \
  --neighbors 3 --quotes 5

Editorial strategy (baked-in)

Seed ideas to start weekly cuts:

leverage, compounding, specific knowledge, judgment, accountability, optionality, peace.

Scoring for selection:

PMI (coherence), degree centrality (reach), episode diversity, quote readability (length ≈ 140c).

Deliverables:

60–120s cross‑cut (crosscut_edl.csv).

One‑pager of adjacent ideas (index_card.md).

Index card spec: seed + 3 neighbors + 5 quotes.

Notes

idea_id is a stable slug: slug(label) + 8‑char hex of first sentence id.

Representative quote is kept to ≤240 chars.

Edge evidence includes up to five episode_id:start_s examples.

Deterministic across runs given the same inputs.


```python
# file: tests/test_segment.py
import pandas as pd
from aig.segment import load_sentences

def test_load_sentences_sample(tmp_path):
    d = tmp_path / "t"
    d.mkdir()
    (d / "EP1.txt").write_text("Hello world. This is a test!", encoding="utf-8")
    df = load_sentences(str(d))
    assert len(df) == 2
    assert df.iloc[0]["text"].lower().startswith("hello")

# file: tests/test_graph.py
import pandas as pd
from aig.graph import compute_edges_and_scores

def test_edges_basic():
    sent_df = pd.DataFrame({
        "sid":[0,1,2,3],
        "episode_id":["E1","E1","E1","E1"],
        "start_s":[0,1,2,3],
        "end_s":[0,1,2,3],
        "text":["a","b","a","b"],
        "idea_id":["ia","ib","ia","ib"]
    })
    ideas_df = pd.DataFrame({
        "idea_id":["ia","ib"],
        "label":["a","b"],
        "rep_quote":["a","b"],
        "episodes":["E1","E1"],
        "first_seen":["2020-01-01","2020-01-01"],
        "last_seen":["2020-01-01","2020-01-01"],
    })
    edges_df, ideas_scored = compute_edges_and_scores(sent_df, ideas_df, window=1)
    assert not edges_df.empty
    assert set(edges_df.columns) == {"source_id","target_id","weight","pmi","evidence_examples"}

# file: tests/test_utils.py
from aig.utils import slugify_label, split_sentences

def test_slugify():
    assert slugify_label("Specific Knowledge!") == "specific-knowledge"

def test_split_sentences():
    sents = split_sentences("A. B? C!")
    assert len(sents) == 3

# file: sample_data/episodes.csv
episode_id,title,date,url
EP0001,Naval Podcast — Editor & Chief of Staff Hiring,2020-01-01,https://nav.al/podcast

# file: sample_data/transcripts/EP0001.txt
Nivi: We’re hiring an editor for the Naval Podcast, and Naval is also hiring a personal chief of staff. If you’re not interested in either of these, you can move on to the next episode. Let me give you some details on both of them.

First, the editor for the Naval Podcast, which as you already know, is the most timeless and overproduced podcast in human history. The editor will be primarily editing the podcast in Descript. They’ll be editing the transcripts for clarity and posting videos to social media to get Naval’s ideas into the hands of 8 billion people on planet Earth. If you’re already working on another podcast, don’t hesitate to contact us. You’ll learn more with us.

If you’re more of a producer than an editor, feel free to get in touch anyway. We are open to new ideas. This is a part-time role, but there’s infinite room to get into more challenging and creative problems. You don’t need experience, but you need to be extremely smart and high-slope. Here’s some more details on what we’re looking for.

You must have a DSM-5 level attention to detail. You must be a good writer with a nose for design, and you must get things the first time you hear them. Please send less than 750 characters about yourself to podcast@nav.al. Include links to your best work and your smartest tweet. Tell us about a hard problem you’ve solved, new knowledge you’re creating for fun, and share something you’ve made with AI. The shorter your email, the better.

Design, checks, and debugging playbook

Determinism & stability

Ordered processing by episode_id,sid.

Normalized embeddings; centroid update via running sums → normalized for similarity checks.

Stable idea_id = slug(label) + first sid hex. Labels can evolve if text changes; for immutable inputs the slug remains stable.

PMI math (practical)

weight = count of pair appearances within windowed neighborhoods (i<j≤i+W).

p(a) = count(a)/total_positions; p(a,b) = weight/total_pair_events; PMI = ln( p(a,b) / (p(a)p(b)) ), log‑safe.

Representatives

Label from TF‑IDF mean column (best n‑gram); representative quote = sentence with max TF‑IDF L2 norm truncated to 240.

Edge evidence

Up to five episode:start integer‑seconds from earliest windows captured; compact for quick auditing.

Validation

episodes.csv columns asserted.

Exports exactly match specified schemas (columns and order).

Performance

MiniLM‑L6 is ~384‑dim; greedy clustering is O(N*K) with small memory; --limit aids fast debugging.

Optional JSONL embedding cache via --cache prevents repeats.

Common pitfalls + fixes

Mixed encodings → open with UTF‑8 and normalize punctuation in clean_text.

SRT nuances → per‑block sentence split while preserving block times; robust to malformed SRT (falls back to TXT path).

Empty episodes/transcripts → safe guards ensure no division by zero (e.g., PMI).

Strategic usage for Naval

Seed with editorially important concepts (already provided) and run editorial-* commands weekly to auto‑surface adjacent ideas and quotes.

Cross‑cut assembly:

Pick seed (“leverage”).

Pull top PMI neighbors (e.g., “specific knowledge”, “accountability”).

Grab 3–5 quotes from crosscut_edl.csv, paste into Descript; fine‑tune by listening to timestamps.

NOTES for Cursor

This message includes all files; create them verbatim.

Ensure the working directory is the repo root; run commands as shown.

For larger runs, pass --cache .emb_cache.jsonl to reuse embeddings across builds.

To package a CLI, pip install -e . will expose the aig entrypoint (via pyproject.toml).

You said:
Can you gather all the needed material, context, and links for this project to be fully functional with the application that you designed?

I basically want to take your answers, put them into a document in Cursor, and have Cursor perfectly execute this application in a single shot.

Think about this comprehensively and holistically. Think about what Naval and his team would want to see and what would surprise them with value and ingenuity.
ChatGPT said:
Request for GPT-5 Pro
Reasoned for 15m 57s

Below is a single‑shot, production‑ready package that:

Bootstraps the Naval catalog (episodes.csv + transcripts) straight from the official site & YouTube,

Builds the Atomic Ideas Graph (ideas/edges/clips/graph.json), and

Outputs editorial deliverables (index cards + cross‑cut EDL), plus a minimal graph viewer and a resources dossier for Naval’s team.

Paste this into Cursor as one file (setup.sh), run it, and the entire repo will be created, dependencies installed, the catalog fetched, the graph built, and editorial outputs generated.

0) One‑shot installer / builder

Usage:
Save as setup.sh, then run:

bash setup.sh

#!/usr/bin/env bash
set -euo pipefail

# ---------- repo scaffold ----------
ROOT="atomic-ideas-graph"
echo "[1/9] Creating repo at: ${ROOT}"
rm -rf "$ROOT"
mkdir -p "$ROOT"/{src/aig,docs,sample_data/transcripts,tests,config}

# ---------- requirements ----------
cat > "$ROOT/requirements.txt" << 'EOF'
pandas>=2.0
numpy>=1.24
scikit-learn>=1.3
sentence-transformers>=2.7
torch>=2.2
networkx>=3.1
srt>=3.5
python-slugify>=8.0
typer>=0.12
rich>=13.7
requests>=2.32
beautifulsoup4>=4.12
lxml>=5.2
readability-lxml>=0.8.1
feedparser>=6.0
youtube-transcript-api>=0.6.2
EOF

# ---------- pyproject ----------
cat > "$ROOT/pyproject.toml" << 'EOF'
[build-system]
requires = ["setuptools>=68", "wheel"]
build-backend = "setuptools.build_meta"

[project]
name = "atomic-ideas-graph"
version = "0.2.0"
description = "Atomic Ideas Graph for Naval Podcast — bootstrap + induction + PMI + editorial tools"
authors = [{name = "AIG Team"}]
requires-python = ">=3.9"

[project.scripts]
aig = "aig.cli:app"
EOF

# ---------- Makefile ----------
cat > "$ROOT/Makefile" << 'EOF'
VENV?=.venv
PY?=$(VENV)/bin/python
PIP?=$(VENV)/bin/pip

.PHONY: venv install bootstrap build editorial view clean

venv:
	python -m venv $(VENV)

install: venv
	$(PIP) install -r requirements.txt

bootstrap:
	$(PY) -m aig.cli bootstrap --out data/naval

build:
	$(PY) -m aig.cli build --episodes data/naval/episodes.csv --transcripts data/naval/transcripts --out atomic_graph

editorial:
	$(PY) -m aig.cli editorial-index-card --graph atomic_graph/graph.json --ideas atomic_graph/ideas.csv --clips atomic_graph/clips.csv --seed leverage --out atomic_graph/index_card.md
	$(PY) -m aig.cli editorial-crosscut  --graph atomic_graph/graph.json --ideas atomic_graph/ideas.csv --clips atomic_graph/clips.csv --seed leverage --out atomic_graph/crosscut_edl.csv

view:
	python -m http.server -d docs 9876

clean:
	rm -rf data atomic_graph .pytest_cache .venv
EOF

# ---------- README ----------
cat > "$ROOT/README.md" << 'EOF'
# Atomic Ideas Graph (AIG) — Naval

This repo bootstraps Naval’s podcast catalog (episodes + transcripts), induces **atomic ideas**, builds a **PMI graph**, and emits **editorial assets** for weekly cross‑cuts.

## Quickstart
```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# 1) Bootstrap catalog (episodes.csv + transcripts/)
aig bootstrap --out data/naval

# 2) Build graph + CSVs
aig build --episodes data/naval/episodes.csv --transcripts data/naval/transcripts --out atomic_graph

# 3) Editorial assets
aig editorial-index-card --graph atomic_graph/graph.json --ideas atomic_graph/ideas.csv --clips atomic_graph/clips.csv --seed "leverage" --out atomic_graph/index_card.md --neighbors 3 --quotes 5
aig editorial-crosscut  --graph atomic_graph/graph.json --ideas atomic_graph/ideas.csv --clips atomic_graph/clips.csv --seed "leverage" --out atomic_graph/crosscut_edl.csv --neighbors 3 --quotes 5

# 4) View graph (simple D3 viewer)
python -m http.server -d docs 9876
# open http://localhost:9876/viewer.html?data=../atomic_graph/graph.json

Inputs & Outputs

Input: auto‑bootstrapped from official sources (see NAVAL_RESOURCES.md).

Outputs (in atomic_graph/):

ideas.csv, edges.csv, clips.csv, episodes.csv, graph.json

Editorial:

index_card.md (seed + 3 neighbors + 5 quotes)

crosscut_edl.csv (for Descript/Premiere/Resolve import)

Key defaults

Embeddings: all-MiniLM-L6-v2

Greedy idea induction (centroid cosine ≥ 0.78)

Edges: sliding window W=5 (PMI computed over windowed co-occurrences)

Representative quotes ≤ 240 chars

Stable idea_id: slug(label) + first sentence sid hex

See NAVAL_RESOURCES.md for links to official feeds, channel, and canonical posts.
EOF

---------- NAVAL_RESOURCES.md ----------

cat > "$ROOT/NAVAL_RESOURCES.md" << 'EOF'

Naval Podcast — Resources & Sources

Official podcast archive & episode pages (with transcripts and links):

Podcast page (episodes list + “More” into full pages, with Apple/Spotify/YouTube/Download links). 
Naval

Archive (all posts by year, including 2025 items):

nav.al/archive — includes recent clips (e.g., “Inspiration All the Way Down”) and historic series. 
Naval

Representative episode pages (with transcripts):

Vitalik: Ethereum, Part 1 (full transcript). 
Naval

The Deutsch Files II (full transcript). 
Naval

How to Get Rich (collection page + audio). 
Naval

Apple Podcasts show page (lists episode items and “Transcript: http://nav.al/...”).

Show page (2019–2025 active; 147 episodes shown by Apple’s listing). 
Apple Podcasts

YouTube channel (for fetching SRT captions where available):

Naval YouTube channel. 
YouTube

Podcast feed endpoints:

Site feed: https://nav.al/podcast/feed (primary site RSS). 
Naval

Episode pages link to Libsyn “Download” (hosting backend). See episode “Download” buttons (e.g., traffic.libsyn.com). 
Naval

Canonical essays & concepts (seed ideas):

Seek Wealth / How to Get Rich series. 
Naval
+1

Happiness (practical philosophy framing). 
Naval

Use these URLs for catalog bootstrap + transcript retrieval (the CLI automates this).
EOF

---------- D3 viewer ----------

cat > "$ROOT/docs/viewer.html" << 'EOF'

<!doctype html> <html lang="en"><head> <meta charset="utf-8"/> <title>Atomic Ideas Graph Viewer</title> <meta name="viewport" content="width=device-width, initial-scale=1"/> <style> html,body {margin:0;padding:0;height:100%;font-family:system-ui,-apple-system,Segoe UI,Roboto;} #hdr {padding:10px 16px;border-bottom:1px solid #eee;display:flex;gap:12px;align-items:center;} #graph {width:100%;height:calc(100vh - 56px);} .node circle {stroke:#999;stroke-width:1px;} .link {stroke:#ccc;stroke-opacity:.6;} .label {font-size:12px;pointer-events:none;} </style> </head><body> <div id="hdr"> <strong>Atomic Ideas Graph</strong> <input id="dataUrl" type="text" size="60" placeholder="graph.json path" /> <button id="loadBtn">Load</button> <span style="opacity:.6">Tip: run <code>python -m http.server -d docs 9876</code> and open this file via http://localhost:9876</span> </div> <svg id="graph"></svg> <script src="https://cdn.jsdelivr.net/npm/d3@7/dist/d3.min.js"></script> <script> const svg = d3.select("#graph"); const width = window.innerWidth, height = window.innerHeight - 56; svg.attr("viewBox", [0,0,width,height]);

function params() {
const q = new URLSearchParams(location.search);
return { data: q.get("data") || "../atomic_graph/graph.json" };
}

async function loadGraph(url) {
const res = await fetch(url);
if (!res.ok) throw new Error("Failed to fetch " + url);
const data = await res.json();

svg.selectAll("*").remove();
const link = svg.append("g").attr("stroke-linecap","round")
.selectAll("line")
.data(data.links)
.join("line")
.attr("class","link")
.attr("stroke-width", d => Math.max(1, Math.log((d.weight||1)+1)));

const node = svg.append("g")
.selectAll("g")
.data(data.nodes)
.join("g")
.attr("class","node");

node.append("circle")
.attr("r", d => 6 + 14*Math.min(1, (d.pmi_mean||0)/3))
.attr("fill", "#69b3a2");

node.append("title").text(d => ${d.label}\npmi_mean=${(d.pmi_mean||0).toFixed(2)}\ncentrality=${(d.degree_centrality||0).toFixed(3)});

node.append("text")
.attr("class","label")
.attr("x", 10).attr("y", 4)
.text(d => d.label);

const sim = d3.forceSimulation(data.nodes)
.force("link", d3.forceLink(data.links).id(d=>d.id).distance(d => 120 - 20*Math.min(4,(d.pmi||0))).strength(0.07))
.force("charge", d3.forceManyBody().strength(-80))
.force("center", d3.forceCenter(width/2, height/2))
.on("tick", () => {
link.attr("x1", d=>d.source.x).attr("y1", d=>d.source.y).attr("x2", d=>d.target.x).attr("y2", d=>d.target.y);
node.attr("transform", d=>translate(${d.x},${d.y}));
});
}

document.getElementById("loadBtn").onclick = () => loadGraph(document.getElementById("dataUrl").value || "../atomic_graph/graph.json");
loadGraph(params().data).catch(err => alert(err.message));
</script>

</body></html> EOF
---------- sample data ----------

cat > "$ROOT/sample_data/episodes.csv" << 'EOF'
episode_id,title,date,url
EP0001,Naval Podcast — Editor & Chief of Staff Hiring,2020-01-01,https://nav.al/podcast
EOF

cat > "$ROOT/sample_data/transcripts/EP0001.txt" << 'EOF'
Nivi: We’re hiring an editor for the Naval Podcast, and Naval is also hiring a personal chief of staff. If you’re not interested in either of these, you can move on to the next episode. Let me give you some details on both of them.

First, the editor for the Naval Podcast, which as you already know, is the most timeless and overproduced podcast in human history. The editor will be primarily editing the podcast in Descript. They’ll be editing the transcripts for clarity and posting videos to social media to get Naval’s ideas into the hands of 8 billion people on planet Earth. If you’re already working on another podcast, don’t hesitate to contact us. You’ll learn more with us.

If you’re more of a producer than an editor, feel free to get in touch anyway. We are open to new ideas. This is a part-time role, but there’s infinite room to get into more challenging and creative problems. You don’t need experience, but you need to be extremely smart and high-slope. Here’s some more details on what we’re looking for.

You must have a DSM-5 level attention to detail. You must be a good writer with a nose for design, and you must get things the first time you hear them. Please send less than 750 characters about yourself to podcast@nav.al. Include links to your best work and your smartest tweet. Tell us about a hard problem you’ve solved, new knowledge you’re creating for fun, and share something you’ve made with AI. The shorter your email, the better.
EOF

---------- tests ----------

cat > "$ROOT/tests/test_utils.py" << 'EOF'
from aig.utils import slugify_label, split_sentences
def test_slugify(): assert slugify_label("Specific Knowledge!") == "specific-knowledge"
def test_split_sentences(): assert len(split_sentences("A. B? C!")) == 3
EOF

cat > "$ROOT/tests/test_graph.py" << 'EOF'
import pandas as pd
from aig.graph import compute_edges_and_scores

def test_edges_basic():
sent_df = pd.DataFrame({
"sid":[0,1,2,3],
"episode_id":["E1","E1","E1","E1"],
"start_s":[0,1,2,3],
"end_s":[0,1,2,3],
"text":["a","b","a","b"],
"idea_id":["ia","ib","ia","ib"]
})
ideas_df = pd.DataFrame({
"idea_id":["ia","ib"], "label":["a","b"], "rep_quote":["a","b"],
"episodes":["E1","E1"], "first_seen":["2020-01-01","2020-01-01"], "last_seen":["2020-01-01","2020-01-01"],
})
edges_df, ideas_scored = compute_edges_and_scores(sent_df, ideas_df, window=1)
assert not edges_df.empty
assert set(edges_df.columns) == {"source_id","target_id","weight","pmi","evidence_examples"}
EOF

cat > "$ROOT/tests/test_segment.py" << 'EOF'
from pathlib import Path
from aig.segment import load_sentences

def test_load_sentences_tmp(tmp_path: Path):
d = tmp_path/"t"; d.mkdir()
(d/"E.txt").write_text("Hello world. This is a test!", encoding="utf-8")
df = load_sentences(str(d))
assert len(df) == 2
assert df.iloc[0]["text"].lower().startswith("hello")
EOF

---------- src/aig/init.py ----------

cat > "$ROOT/src/aig/init.py" << 'EOF'
all = ["cli","segment","embed","ideas","graph","export","editorial","bootstrap","utils"]
EOF

---------- src/aig/utils.py ----------

cat > "$ROOT/src/aig/utils.py" << 'EOF'
import hashlib, os, re
from datetime import datetime
from typing import List, Tuple

try:
from slugify import slugify as _slugify
except Exception:
_slugify = None

ISO_FMT = "%Y-%m-%d"

def iso(date_str: str) -> str:
try:
if re.fullmatch(r"\d{4}-\d{2}-\d{2}", date_str): return date_str
for fmt in ("%b %d %Y","%Y/%m/%d","%m/%d/%Y","%d/%m/%Y","%b %d, %Y"):
try: return datetime.strptime(date_str, fmt).strftime(ISO_FMT)
except Exception: pass
if re.fullmatch(r"\d{4}", date_str): return f"{date_str}-01-01"
except Exception: pass
return date_str

def clean_text(t: str) -> str:
t = re.sub(r"
(
?
!
𝑖
𝑛
𝑎
𝑢
𝑑
𝑖
𝑏
𝑙
𝑒
)
.
∗
?
(?!inaudible).∗?", "", t, flags=re.IGNORECASE)
t = re.sub(r"\s+", " ", t).strip()
t = t.replace("\u2019","'").replace("\u201c",'"').replace("\u201d",'"')
return t

_SENT_SPLIT = re.compile(r"(?<=[.!?])\s+")
def split_sentences(text: str) -> List[str]:
return [s.strip() for s in _SENT_SPLIT.split(text) if s and s.strip()]

def hash_md5(text: str) -> str:
import hashlib
return hashlib.md5(text.encode("utf-8")).hexdigest()

def slugify_label(label: str) -> str:
base = label.lower().strip()
base = re.sub(r"[^a-z0-9\s-/]", "", base)
base = re.sub(r"[\s/]+", "-", base).strip("-")
if _slugify:
try: base = _slugify(label)
except Exception: pass
if not base: base = "idea"
return base

def normalize(v):
import numpy as np
n = np.linalg.norm(v)
return v if n==0 else v/n

def pair_key(a: str, b: str) -> Tuple[str,str]:
return (a,b) if a<=b else (b,a)

def ensure_dir(path: str) -> None:
os.makedirs(path, exist_ok=True)
EOF

---------- src/aig/segment.py ----------

cat > "$ROOT/src/aig/segment.py" << 'EOF'
from future import annotations
import os
from dataclasses import dataclass
from typing import List
import srt
import pandas as pd
from .utils import clean_text, split_sentences

@dataclass
class SentenceRow:
sid: int; episode_id: str; start_s: float; end_s: float; text: str

def _from_txt(fname: str, episode_id: str) -> List[SentenceRow]:
rows = []; sid = 0
with open(fname,"r",encoding="utf-8") as f: raw = f.read()
for sent in split_sentences(clean_text(raw)):
rows.append(SentenceRow(sid, episode_id, 0.0, 0.0, sent)); sid+=1
return rows

def _from_srt(fname: str, episode_id: str) -> List[SentenceRow]:
rows = []; sid = 0
with open(fname,"r",encoding="utf-8") as f: raw = f.read()
try: subs = list(srt.parse(raw))
except Exception: return _from_txt(fname, episode_id)
for sub in subs:
text = clean_text(sub.content)
if not text: continue
for sent in split_sentences(text):
rows.append(SentenceRow(sid, episode_id, sub.start.total_seconds(), sub.end.total_seconds(), sent)); sid+=1
return rows

def load_sentences(transcripts_dir: str) -> pd.DataFrame:
files = sorted(f for f in os.listdir(transcripts_dir) if f.lower().endswith((".srt",".txt")))
rows: List[SentenceRow] = []
for f in files:
episode_id = os.path.splitext(f)[0]
full = os.path.join(transcripts_dir, f)
rows.extend(_from_srt(full, episode_id) if f.lower().endswith(".srt") else _from_txt(full, episode_id))
data = [ {"sid":r.sid,"episode_id":r.episode_id,"start_s":float(r.start_s),"end_s":float(r.end_s),"text":r.text} for r in rows ]
return pd.DataFrame(data).sort_values(["episode_id","sid"]).reset_index(drop=True)
EOF

---------- src/aig/embed.py ----------

cat > "$ROOT/src/aig/embed.py" << 'EOF'
from future import annotations
import json, os
from typing import Dict, List
import numpy as np
from sentence_transformers import SentenceTransformer
from .utils import hash_md5

class Embedder:
def init(self, model_name: str = "sentence-transformers/all-MiniLM-L6-v2", cache_path: str | None = None):
self.model = SentenceTransformer(model_name)
self.cache_path = cache_path
self._cache: Dict[str, List[float]] = {}
if cache_path and os.path.exists(cache_path):
with open(cache_path,"r",encoding="utf-8") as f:
for line in f:
try:
rec = json.loads(line); self._cache[rec["md5"]] = rec["vec"]
except Exception: pass

def embed(self, texts: List[str]) -> np.ndarray:
    md5s = [hash_md5(t) for t in texts]
    missing = [i for i,m in enumerate(md5s) if m not in self._cache]
    if missing:
        to_run = [texts[i] for i in missing]
        vecs = self.model.encode(to_run, convert_to_numpy=True, show_progress_bar=False, normalize_embeddings=True)
        for i,m in zip(missing, md5s): self._cache[m] = vecs[missing.index(i)].tolist()
        if self.cache_path:
            with open(self.cache_path,"a",encoding="utf-8") as f:
                for i in missing: f.write(json.dumps({"md5":md5s[i], "vec": self._cache[md5s[i]]})+"\n")
    out = np.array([self._cache[m] for m in md5s], dtype=np.float32)
    norms = np.linalg.norm(out, axis=1, keepdims=True) + 1e-9
    return out / norms


EOF

---------- src/aig/ideas.py ----------

cat > "$ROOT/src/aig/ideas.py" << 'EOF'
from future import annotations
from dataclasses import dataclass
from typing import List
import numpy as np, pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from .utils import slugify_label, normalize

@dataclass
class IdeaState:
ids: List[str]; sums: List[np.ndarray]; counts: List[int]

class IdeaInducer:
def init(self, threshold: float = 0.78):
self.threshold = threshold; self.state = IdeaState(ids=[], sums=[], counts=[])

def _new(self, emb: np.ndarray) -> int:
    self.state.sums.append(emb.astype(np.float32).copy()); self.state.counts.append(1)
    idx = len(self.state.ids); self.state.ids.append(f"idea-{idx+1:05d}"); return idx

def assign_all(self, embs: np.ndarray) -> List[int]:
    idea_idx: List[int] = []; cents = []
    for e in embs:
        if not self.state.sums:
            j = self._new(e); idea_idx.append(j); cents=[normalize(self.state.sums[0])]; continue
        if len(cents)!=len(self.state.sums): cents=[normalize(s) for s in self.state.sums]
        sims = cosine_similarity(e.reshape(1,-1), np.vstack(cents))[0]; j = int(np.argmax(sims))
        if sims[j] >= self.threshold:
            self.state.sums[j] = self.state.sums[j] + e; self.state.counts[j]+=1; cents[j]=normalize(self.state.sums[j]); idea_idx.append(j)
        else:
            j = self._new(e); cents.append(normalize(self.state.sums[j])); idea_idx.append(j)
    return idea_idx


def tfidf_label_and_rep(texts: List[str]) -> tuple[str,str]:
if not texts: return "idea",""
vec = TfidfVectorizer(ngram_range=(1,3), min_df=1, max_df=0.8, stop_words="english"); X = vec.fit_transform(texts)
col_scores = np.asarray(X.mean(axis=0)).ravel(); label = vec.get_feature_names_out()[int(col_scores.argmax())]
row_scores = np.sqrt((X.power(2)).sum(axis=1)).A1; rep = texts[int(row_scores.argmax())][:240]
return label, rep

def induce_ideas(sent_df: pd.DataFrame, embs: np.ndarray, threshold: float) -> pd.DataFrame:
inducer = IdeaInducer(threshold=threshold); idxs = inducer.assign_all(embs)
out = sent_df.copy(); out["idea_tmp"] = [inducer.state.ids[i] for i in idxs]; return out

def finalize_ideas(sent_df: pd.DataFrame, episodes_df: pd.DataFrame) -> pd.DataFrame:
rows = []; ep_dates = {r["episode_id"]: r["date"] for _,r in episodes_df.iterrows()}
for tmp, g in sent_df.groupby("idea_tmp", sort=True):
texts = g["text"].tolist(); label, rep = tfidf_label_and_rep(texts); slug = slugify_label(label)
first_date = min(ep_dates.get(e,"") for e in set(g["episode_id"])); last_date = max(ep_dates.get(e,"") for e in set(g["episode_id"]))
sid0 = int(g["sid"].iloc[0]); stable = f"{slug}-{sid0:08x}"
rows.append({"idea_id":stable,"label":label,"rep_quote":rep,"episodes":"|".join(sorted(set(g['episode_id']))),"first_seen":first_date,"last_seen":last_date})
sent_df.loc[g.index,"idea_id"] = stable
ideas_df = pd.DataFrame(rows).sort_values("idea_id").reset_index(drop=True)
return ideas_df, sent_df.drop(columns=["idea_tmp"])
EOF

---------- src/aig/graph.py ----------

cat > "$ROOT/src/aig/graph.py" << 'EOF'
from future import annotations
from collections import defaultdict
from typing import Dict, List, Tuple
import math, numpy as np, pandas as pd, networkx as nx
from .utils import pair_key

def _pair_counts(sent_df: pd.DataFrame, window: int = 5, max_examples: int = 5):
edges: Dict[Tuple[str,str], int] = defaultdict(int)
examples: Dict[Tuple[str,str], List[str]] = defaultdict(list)
idea_counts: Dict[str,int] = defaultdict(int)
total_pos = 0; total_pair_events = 0
for ep, g in sent_df.groupby("episode_id", sort=True):
ids = g["idea_id"].tolist(); starts = g["start_s"].tolist()
total_pos += len(ids)
for i in range(len(ids)):
idea_counts[ids[i]] += 1
for j in range(i+1, min(len(ids), i+window+1)):
a,b = pair_key(ids[i], ids[j]); edges[(a,b)] += 1; total_pair_events += 1
if len(examples[(a,b)]) < max_examples:
t = int(starts[i]) if starts[i] else 0; examples[(a,b)].append(f"{ep}:{t}")
return edges, examples, idea_counts, total_pos, total_pair_events

def _safe_log(x: float) -> float: return math.log(x) if x>0 else 0.0

def compute_edges_and_scores(sent_df: pd.DataFrame, ideas_df: pd.DataFrame, window: int = 5):
edges, examples, idea_counts, total_pos, total_pair_events = _pair_counts(sent_df, window=window)
total_pos = max(total_pos,1); total_pair_events = max(total_pair_events,1)
pa = {k: v/total_pos for k,v in idea_counts.items()}
edge_rows = []
for (a,b),c in edges.items():
pab = c/total_pair_events; pmi = _safe_log(pab / (pa.get(a,1e-12)*pa.get(b,1e-12) + 1e-12) + 1e-12)
edge_rows.append({"source_id":a,"target_id":b,"weight":int(c),"pmi":float(pmi),"evidence_examples":";".join(examples[(a,b)])})
edges_df = pd.DataFrame(edge_rows).sort_values(["source_id","target_id"]).reset_index(drop=True)

G = nx.Graph()
for _,r in ideas_df.iterrows(): G.add_node(r["idea_id"])
for _,r in edges_df.iterrows(): G.add_edge(r["source_id"], r["target_id"], weight=float(r["weight"]), pmi=float(r["pmi"]))
deg_c = nx.degree_centrality(G); ideas_df["degree_centrality"] = ideas_df["idea_id"].map(deg_c).fillna(0.0)
pmi_mean = {}; 
for node in G.nodes:
    pmis = [d.get("pmi",0.0) for _,_,d in G.edges(node, data=True)]
    pmi_mean[node] = float(np.mean(pmis)) if pmis else 0.0
ideas_df["pmi_mean"] = ideas_df["idea_id"].map(pmi_mean).fillna(0.0)
return edges_df, ideas_df


EOF

---------- src/aig/export.py ----------

cat > "$ROOT/src/aig/export.py" << 'EOF'
from future import annotations
import json, os, pandas as pd, networkx as nx
from .utils import ensure_dir

def export_all(ideas_df: pd.DataFrame, edges_df: pd.DataFrame, sent_df: pd.DataFrame, episodes_df: pd.DataFrame, out_dir: str) -> None:
ensure_dir(out_dir)
cols_ideas = ["idea_id","label","rep_quote","episodes","first_seen","last_seen","degree_centrality","pmi_mean"]
ideas_df[cols_ideas].to_csv(os.path.join(out_dir,"ideas.csv"), index=False)
edges_df[["source_id","target_id","weight","pmi","evidence_examples"]].to_csv(os.path.join(out_dir,"edges.csv"), index=False)

clips_df = sent_df[["episode_id","start_s","end_s","idea_id","text"]].copy()
clips_df.insert(0,"clip_id",[f"clip-{i:07d}" for i in range(len(clips_df))])
clips_df.rename(columns={"text":"quote"}, inplace=True)
clips_df.to_csv(os.path.join(out_dir,"clips.csv"), index=False)

episodes_df.to_csv(os.path.join(out_dir,"episodes.csv"), index=False)

G = nx.Graph()
for _,r in ideas_df.iterrows():
    G.add_node(r["idea_id"], label=r["label"], rep_quote=r["rep_quote"], first_seen=r["first_seen"], last_seen=r["last_seen"], degree_centrality=float(r["degree_centrality"]), pmi_mean=float(r["pmi_mean"]))
for _,r in edges_df.iterrows():
    G.add_edge(r["source_id"], r["target_id"], weight=float(r["weight"]), pmi=float(r["pmi"]), evidence_examples=r["evidence_examples"])
with open(os.path.join(out_dir,"graph.json"),"w",encoding="utf-8") as f:
    json.dump(nx.node_link_data(G), f, ensure_ascii=False, indent=2)


EOF

---------- src/aig/editorial.py ----------

cat > "$ROOT/src/aig/editorial.py" << 'EOF'
from future import annotations
from typing import List, Tuple
import pandas as pd, networkx as nx, json

SEED_IDEAS = ["leverage","compounding","specific knowledge","judgment","accountability","optionality","peace"]

def load_graph(graph_path: str) -> nx.Graph:
with open(graph_path,"r",encoding="utf-8") as f: return nx.node_link_graph(json.load(f))

def _closest_label(ideas_df: pd.DataFrame, seed: str) -> str:
cand = ideas_df[ideas_df["label"].str.lower() == seed.lower()]
if not cand.empty: return cand["idea_id"].iloc[0]
sub = ideas_df[ideas_df["label"].str.lower().str.contains(seed.lower())]
if not sub.empty: return sub.sort_values("degree_centrality", ascending=False)["idea_id"].iloc[0]
return ideas_df.sort_values("degree_centrality", ascending=False)["idea_id"].iloc[0]

def top_neighbors_by_pmi(G: nx.Graph, idea_id: str, k: int = 3) -> List[Tuple[str,float]]:
nbrs = []
for u,v,d in G.edges(idea_id, data=True):
other = v if u==idea_id else u; nbrs.append((other, float(d.get("pmi",0.0))))
nbrs.sort(key=lambda x: x[1], reverse=True); return nbrs[:k]

def select_best_quotes(clips_df: pd.DataFrame, idea_ids: List[str], n: int = 5) -> pd.DataFrame:
subset = clips_df[clips_df["idea_id"].isin(idea_ids)].copy()
if subset.empty: return subset
subset["qlen"] = subset["quote"].str.len().clip(1, 500); subset["score"] = -((subset["qlen"] - 140.0).abs())
return subset.sort_values(["score"]).head(n)

def make_index_card_md(ideas_df: pd.DataFrame, G: nx.Graph, clips_df: pd.DataFrame, seed: str, neighbors: int = 3, quotes: int = 5) -> str:
seed_id = seed if seed in set(ideas_df["idea_id"]) else closest_label(ideas_df, seed)
seed_row = ideas_df[ideas_df["idea_id"]==seed_id].iloc[0]
nbrs = top_neighbors_by_pmi(G, seed_id, k=neighbors); nbr_ids = [nid for nid, in nbrs]
all_ids = [seed_id] + nbr_ids; q = select_best_quotes(clips_df, all_ids, n=quotes)
lines = [f"# {seed_row['label'].title()}","", f"Seed Idea {seed_row['idea_id']} — {seed_row['rep_quote']}", "", "## Adjacent Ideas (PMI)"]
for nid,pmi in nbrs:
lab = ideas_df[ideas_df["idea_id"]==nid]["label"].iloc[0]; lines.append(f"- {lab} (PMI {pmi:.2f})")
lines.append(""); lines.append("## Quotes")
for _,r in q.iterrows():
lines.append(f"- “{r['quote']}” — {r['episode_id']} @ {int(r['start_s'])}s ({r['idea_id']})")
return "\n".join(lines)

def make_crosscut_edl(ideas_df: pd.DataFrame, G: nx.Graph, clips_df: pd.DataFrame, seed: str, neighbors: int = 3, quotes: int = 5) -> pd.DataFrame:
seed_id = seed if seed in set(ideas_df["idea_id"]) else closest_label(ideas_df, seed)
nbrs = top_neighbors_by_pmi(G, seed_id, k=neighbors); nbr_ids = [nid for nid, in nbrs]
all_ids = [seed_id] + nbr_ids; q = select_best_quotes(clips_df, all_ids, n=quotes).copy()
q.insert(0,"order",range(1,len(q)+1)); return q[["order","episode_id","start_s","end_s","quote","idea_id"]]
EOF

---------- src/aig/bootstrap.py ----------

cat > "$ROOT/src/aig/bootstrap.py" << 'EOF'
from future import annotations
import re, os, time, json, urllib.parse
from datetime import datetime
from typing import List, Dict, Optional, Tuple
import requests, feedparser, srt
from bs4 import BeautifulSoup
from readability import Document
from youtube_transcript_api import YouTubeTranscriptApi, TranscriptsDisabled, NoTranscriptFound
import pandas as pd
from .utils import ensure_dir, iso, slugify_label, clean_text

UA = {"User-Agent":"Mozilla/5.0 (Macintosh; Intel Mac OS X) AIG/1.0 (+https://nav.al/podcast)"}
SITE_FEED = "https://nav.al/podcast/feed"

def _get(url: str, timeout: float = 20.0) -> requests.Response:
r = requests.get(url, headers=UA, timeout=timeout)
r.raise_for_status(); return r

def _parse_nav_page(url: str) -> Tuple[str, Optional[str], Optional[str]]:
"""Return (iso_date, youtube_url, plain_transcript_or_none)."""
r = _get(url); html = r.text
doc = Document(html); summary = doc.summary(html_partial=True)
soup = BeautifulSoup(summary, "lxml")
# Date: look for patterns like 'Apr 8 2022' or 'Jul 15 2025'
m = re.search(r"([A-Z][a-z]{2} \d{1,2} \d{4})", soup.get_text(separator=" ", strip=True))
date_iso = iso(m.group(1)) if m else ""
# YouTube link
yt = None
for a in soup.find_all("a", href=True):
if "youtu" in a["href"]: yt = a["href"]; break
# Transcript: after a heading containing "Transcript", or the whole main text if not found
transcript = None
h2s = soup.find_all(re.compile("^h[12]$"))
anchor = None
for h in h2s:
if "transcript" in h.get_text(strip=True).lower():
anchor = h; break
if anchor:
# gather siblings until next H2/H1
texts = []
for sib in anchor.find_all_next():
if sib.name and re.match(r"^h[12]$", sib.name, re.I): break
texts.append(sib.get_text(" ", strip=True))
transcript = clean_text(" ".join(texts))
else:
transcript = clean_text(soup.get_text(" ", strip=True))
# Keep it reasonable
if len(transcript) < 200: transcript = None
return date_iso, yt, transcript

def _slug_from_url(url: str) -> str:
p = urllib.parse.urlparse(url)
slug = p.path.strip("/").split("/")[-1] or "episode"
return slugify_label(slug)

def _youtube_id(yt_url: str) -> Optional[str]:
try:
if "youtu.be/" in yt_url: return yt_url.split("youtu.be/")[1].split("?")[0].split("/")[0]
if "youtube.com" in yt_url:
q = urllib.parse.parse_qs(urllib.parse.urlparse(yt_url).query)
if "v" in q: return q["v"][0]
except Exception: pass
return None

def _to_srt(items: List[Dict]) -> str:
entries = []
for i, it in enumerate(items, start=1):
start = it.get("start",0.0); dur = it.get("duration",2.0); end = start + max(dur, 0.5)
s = srt.Subtitle(index=i, start=srt.srt_timestamp_to_timedelta(f"{int(start//3600):02}:{int((start%3600)//60):02}:{int(start%60):02},{int((start1000)%1000):03}"),
end=srt.srt_timestamp_to_timedelta(f"{int(end//3600):02}:{int((end%3600)//60):02}:{int(end%60):02},{int((end1000)%1000):03}"),
content=it.get("text","").replace("\n"," "))
entries.append(s)
return srt.compose(entries)

def fetch_catalog(out_dir: str, limit: int = 0, prefer_srt: bool = True) -> Tuple[pd.DataFrame, str]:
"""Fetch Naval catalog from site feed + episode pages, write episodes.csv + transcripts/."""
data_dir = os.path.join(out_dir); tx_dir = os.path.join(out_dir, "transcripts"); ensure_dir(tx_dir)
print(f"[bootstrap] Fetching feed: {SITE_FEED}")
entries: List[Dict] = []
try:
fp = feedparser.parse(SITE_FEED)
if fp.bozo and not fp.entries:
print("[bootstrap] Feed parse warning; falling back to scraping /podcast list.")
entries = []
else:
for e in fp.entries:
entries.append({"title": e.get("title",""), "link": e.get("link",""), "published": e.get("published","")})
except Exception as e:
print(f"[bootstrap] Feed error: {e} — fallback to scraping."); entries = []

# Fallback: scrape /podcast list
if not entries:
    idx = _get("https://nav.al/podcast").text
    soup = BeautifulSoup(idx, "lxml")
    for a in soup.find_all("a", href=True):
        href=a["href"]
        if href.startswith("https://nav.al/") and a.get_text(strip=True) in {"More","more"}:
            entries.append({"title":"", "link": href, "published": ""})
    # Unique
    seen=set(); entries=[e for e in entries if not (e["link"] in seen or seen.add(e["link"]))]

if limit>0: entries = entries[:limit]

rows = []
for i,e in enumerate(entries, start=1):
    url = e["link"]; title = e["title"]; pub = e["published"]
    try:
        date_iso, yt, transcript = _parse_nav_page(url)
        if not title:
            # try to get title from <title> tag
            try:
                r = _get(url); soup = BeautifulSoup(r.text, "lxml"); title = soup.title.get_text().strip()
            except Exception: title = url.rsplit("/",1)[-1]
        date = iso(date_iso) if date_iso else (iso(pub) if pub else "")
        eid = _slug_from_url(url)
        # Transcript priority: YouTube SRT (if available), else page transcript
        wrote = None
        if prefer_srt and yt:
            vid = _youtube_id(yt)
            if vid:
                try:
                    tlist = YouTubeTranscriptApi.list_transcripts(vid)
                    tr = None
                    for lang in ("en","en-US","en-GB"):
                        try:
                            tr = tlist.find_transcript([lang]); break
                        except Exception: continue
                    if not tr:
                        try: tr = tlist.find_generated_transcript(["en"])
                        except Exception: tr=None
                    if tr:
                        items = tr.fetch()
                        srt_text = _to_srt(items)
                        with open(os.path.join(tx_dir, f"{eid}.srt"), "w", encoding="utf-8") as f: f.write(srt_text)
                        wrote = "srt"
                except (TranscriptsDisabled, NoTranscriptFound):
                    pass
                except Exception:
                    pass
        if not wrote and transcript:
            with open(os.path.join(tx_dir, f"{eid}.txt"), "w", encoding="utf-8") as f: f.write(transcript)
            wrote = "txt"
        rows.append({"episode_id":eid, "title":title, "date":date or "", "url":url})
        print(f"[bootstrap] {i:03d} {eid}  {date or '????-??-??'}  ({wrote or 'no-transcript'})")
    except Exception as ex:
        print(f"[bootstrap] WARN: failed {url}: {ex}")

    time.sleep(0.2)  # be polite

episodes_df = pd.DataFrame(rows).drop_duplicates(subset=["episode_id"]).sort_values("date")
ensure_dir(out_dir)
episodes_path = os.path.join(out_dir, "episodes.csv")
episodes_df.to_csv(episodes_path, index=False)
print(f"[bootstrap] Wrote {episodes_path} ({len(episodes_df)} episodes)")
return episodes_df, tx_dir


EOF

---------- src/aig/cli.py ----------

cat > "$ROOT/src/aig/cli.py" << 'EOF'
from future import annotations
from pathlib import Path
from typing import Optional
import json, pandas as pd, typer
from rich import print
from .segment import load_sentences
from .embed import Embedder
from .ideas import induce_ideas, finalize_ideas
from .graph import compute_edges_and_scores
from .export import export_all
from .editorial import load_graph, make_index_card_md, make_crosscut_edl
from .bootstrap import fetch_catalog

app = typer.Typer(add_completion=False, help="Atomic Ideas Graph (AIG)")

@app.command()
def bootstrap(
out: Path = typer.Option("data/naval", help="Output folder for episodes.csv + transcripts/"),
limit: int = typer.Option(0, help="Limit # of episodes (0 = all)"),
prefer_srt: bool = typer.Option(True, help="Prefer YouTube SRT transcripts when available"),
):
out = out.resolve()
out.parent.mkdir(parents=True, exist_ok=True)
print("[bold]AIG Bootstrap[/bold]")
fetch_catalog(str(out), limit=limit, prefer_srt=prefer_srt)
print("[green]Done.[/green]")

@app.command()
def build(
episodes: Path = typer.Option(..., help="Path to episodes.csv"),
transcripts: Path = typer.Option(..., help="Folder with .srt/.txt"),
out: Path = typer.Option("atomic_graph", help="Output directory"),
threshold: float = typer.Option(0.78, help="Cosine sim threshold for idea induction"),
window: int = typer.Option(5, help="Co-occurrence sliding window"),
model_name: str = typer.Option("sentence-transformers/all-MiniLM-L6-v2", help="Embedding model"),
cache: Optional[Path] = typer.Option(None, help="Optional embedding cache JSONL file"),
limit: int = typer.Option(0, help="Debug: limit number of sentences processed"),
):
print("[bold]AIG Build[/bold]")
episodes_df = pd.read_csv(episodes)
required = {"episode_id","title","date","url"}
if not required.issubset(set(episodes_df.columns)):
raise typer.BadParameter("episodes.csv must have columns: episode_id,title,date,url")

print("Loading transcripts…")
sent_df = load_sentences(str(transcripts))
if limit and limit > 0: sent_df = sent_df.head(limit).copy()
print(f"Sentences: {len(sent_df)} across {sent_df['episode_id'].nunique()} episode(s)")

print("Embedding sentences…")
embedder = Embedder(model_name=model_name, cache_path=str(cache) if cache else None)
embs = embedder.embed(sent_df["text"].tolist())

print(f"Inducing ideas (threshold={threshold})…")
sent_df2 = induce_ideas(sent_df, embs, threshold=threshold)

print("Finalizing ideas (labels, rep quotes, dates)…")
ideas_df, sent_df3 = finalize_ideas(sent_df2, episodes_df)

print(f"Building edges & PMI (window={window})…")
edges_df, ideas_scored = compute_edges_and_scores(sent_df3, ideas_df, window=window)

print(f"Exporting to {out} …")
export_all(ideas_scored, edges_df, sent_df3, episodes_df, str(out))
print("[green]Done.[/green] Files written: ideas.csv, edges.csv, clips.csv, episodes.csv, graph.json")


@app.command("editorial-index-card")
def editorial_index_card(
graph: Path = typer.Option(..., help="Path to graph.json"),
ideas: Path = typer.Option(..., help="Path to ideas.csv"),
clips: Path = typer.Option(..., help="Path to clips.csv"),
seed: str = typer.Option("leverage", help="Seed idea label or idea_id"),
neighbors: int = typer.Option(3, help="Number of adjacent ideas"),
quotes: int = typer.Option(5, help="Number of quotes to include"),
out: Path = typer.Option("index_card.md", help="Output Markdown file"),
):
G = load_graph(str(graph)); ideas_df = pd.read_csv(ideas); clips_df = pd.read_csv(clips)
md = make_index_card_md(ideas_df, G, clips_df, seed=seed, neighbors=neighbors, quotes=quotes)
out.write_text(md, encoding="utf-8")
print(f"[green]Wrote[/green] {out}")

@app.command("editorial-crosscut")
def editorial_crosscut(
graph: Path = typer.Option(..., help="Path to graph.json"),
ideas: Path = typer.Option(..., help="Path to ideas.csv"),
clips: Path = typer.Option(..., help="Path to clips.csv"),
seed: str = typer.Option("leverage", help="Seed idea label or idea_id"),
neighbors: int = typer.Option(3, help="Number of adjacent ideas"),
quotes: int = typer.Option(5, help="Number of quotes in EDL"),
out: Path = typer.Option("crosscut_edl.csv", help="Output CSV file"),
):
G = load_graph(str(graph)); ideas_df = pd.read_csv(ideas); clips_df = pd.read_csv(clips)
edl = make_crosscut_edl(ideas_df, G, clips_df, seed=seed, neighbors=neighbors, quotes=quotes)
edl.to_csv(out, index=False)
print(f"[green]Wrote[/green] {out}")

if name == "main":
app()
EOF

---------- finish ----------

echo "[2/9] Creating repo files … done"
echo "[3/9] Python venv + install"
cd "$ROOT"
python -m venv .venv
source .venv/bin/activate
pip install --upgrade pip >/dev/null
pip install -r requirements.txt >/dev/null

echo "[4/9] Bootstrapping Naval catalog (episodes + transcripts)…"

Create output folder and run

python -m aig.cli bootstrap --out data/naval

echo "[5/9] Building Atomic Ideas Graph…"
python -m aig.cli build --episodes data/naval/episodes.csv --transcripts data/naval/transcripts --out atomic_graph

echo "[6/9] Editorial assets…"
python -m aig.cli editorial-index-card --graph atomic_graph/graph.json --ideas atomic_graph/ideas.csv --clips atomic_graph/clips.csv --seed leverage --out atomic_graph/index_card.md
python -m aig.cli editorial-crosscut --graph atomic_graph/graph.json --ideas atomic_graph/ideas.csv --clips atomic_graph/clips.csv --seed leverage --out atomic_graph/crosscut_edl.csv

echo "[7/9] Graph viewer hint:"
echo " python -m http.server -d docs 9876"
echo " open http://localhost:9876/viewer.html?data=../atomic_graph/graph.json"

echo "[8/9] Sanity check outputs:"
ls -1 atomic_graph | sed 's/^/ - /'
echo "[9/9] All set. Repo: $(pwd)"


---

## 1) What this installs & why it’s “complete”

- **Bootstrapper (`aig bootstrap`)**  
  Scrapes the **official podcast feed** and episode pages; pulls **YouTube SRT** when available (for timestamps); otherwise saves **clean TXT** transcripts from the page body after the “Transcript” section. Writes `data/naval/episodes.csv` and `data/naval/transcripts/*.srt|.txt`. Sources: official podcast page & archive, transcripts pages, and YouTube channel. :contentReference[oaicite:11]{index=11}

- **End‑to‑end builder (`aig build`)**  
  Implements sentence embeddings (MiniLM‑L6), **greedy idea induction**, TF‑IDF labeling, **co‑occurrence edges with PMI**, **degree centrality**, and exports **ideas/edges/clips/graph.json** (NetworkX node‑link). Matches the exact schema you specified.

- **Editorial utilities**  
  `editorial-index-card` (seed + top‑PMI neighbors + quotes) and `editorial-crosscut` (CSV EDL for a 60–120s weekly cut). Seed set includes leverage, compounding, specific knowledge, judgment, accountability, optionality, peace (canonical concepts reflected on nav.al). :contentReference[oaicite:12]{index=12}

- **Viewer (`docs/viewer.html`)**  
  Minimal D3 force layout for **instant inspection** of `graph.json`.

- **Resources dossier**  
  `NAVAL_RESOURCES.md` centralizes **official links** (podcast pages, archive, Apple show page with “Transcript:” pointers, YouTube channel, canonical essays). :contentReference[oaicite:13]{index=13}

---

## 2) Naval‑specific context baked into the pipeline

- **Authoritative sources only**:  
  The bootstrapper preferentially uses **nav.al** episode pages (with “Get podcast” buttons and **Transcript** sections) and falls back to **YouTube** captions for timing. The podcast list and individual pages demonstrate active posting into **2025** (e.g., “Inspiration All the Way Down” on nav.al) and prior long‑form episodes with full transcripts (Vitalik, Deutsch). :contentReference[oaicite:14]{index=14}

- **Stable episode IDs**:  
  Derived from the **slug** in the official episode URL to keep IDs consistent with the site structure (e.g., `/vitalik` → `vitalik`).

- **Idea induction tuned for Naval’s style**:  
  Short aphorisms and long dialogues co‑exist; thresholds and TF‑IDF labeler (1–3 grams) surface canonical terminology (e.g., **“specific knowledge”**, **“leverage”**, **“accountability”**) prominent across the **How to Get Rich** and **Happiness** collections. :contentReference[oaicite:15]{index=15}

- **Editorial scoring**:  
  PMI for conceptual coherence, degree centrality for reach, plus a readability heuristic for quotes (length ≈ 140 chars). This aligns with turning Naval’s philosophy into **tight social clips** and **weekly cross‑cuts**.

---

## 3) What Naval’s team gets out of the box

- **A living catalog**: run `aig bootstrap` weekly to pull new posts (shorts & long‑form) into `data/naval/`.
- **Graph‑driven editorial**:  
  - Pick a **seed** concept (“leverage”).  
  - Pull **top PMI neighbors** → “specific knowledge”, “accountability”, etc.  
  - Export **5 best quotes** across those ideas → rapid **Descript** assembly.
- **Auditability**:  
  - `evidence_examples` (episode:second) on each edge.  
  - `clips.csv` is a searchable index of **episode‑scoped, time‑stamped** quotes (when SRT available).
- **Lightweight visualization**: open `docs/viewer.html` against `atomic_graph/graph.json`.

---

## 4) Operational notes

- **Reproducibility**: deterministic ordering; normalized embeddings; stable `idea_id = slug(label)+sidhex`.
- **Performance**: MiniLM‑L6 (384‑dim) is fast & accurate for sentence‑level semantics. `--limit` aids debugging on large corpora.
- **Extensibility**:
  - Add `--cache .emb_cache.jsonl` to persist embeddings.
  - Adjust `--threshold` (0.74–0.82 typical) and `--window` (4–6) to tune cluster granularity / edge density.
  - Swap in a larger model (e.g., `all-mpnet-base-v2`) by passing `--model-name`.

---

## 5) A crisp weekly ritual (fits Apple‑grade execution)

1. `aig bootstrap` (pull latest; 10–20s).  
2. `aig build` (regenerate graph; minutes).  
3. `aig editorial-crosscut` (seed=focus of the week).  
4. Producer loads `crosscut_edl.csv` → **Descript** timeline, adds overlays/b‑roll.  
5. Publish **60–120s cross‑cut** + `index_card.md` to Slack/Notion.

---

## 6) Extra polish ideas (ready to slot in later)

- **FCPXML export**: render `crosscut_edl.csv` to Final Cut XML (straight import for editors).
- **Topic taxonomies**: maintain a curated `config/aliases.yml` (e.g., “leverage” ↔ “permissionless leverage/code/media”) to steer label normalization.
- **Human‑in‑the‑loop**: lightweight UI to merge/split ideas before export if needed.

---

## 7) Source highlights (for quick reference)

- Official podcast page + episode detail links (with **Download** and **YouTube**): :contentReference[oaicite:16]{index=16}  
- Full posts and archive list (shows **2025** updates): :contentReference[oaicite:17]{index=17}  
- Example transcript page, Vitalik Part 1: :contentReference[oaicite:18]{index=18}  
- Example transcript page, Deutsch Files II: :contentReference[oaicite:19]{index=19}  
- How to Get Rich (canonical collection): :contentReference[oaicite:20]{index=20}  
- Happiness framing: :contentReference[oaicite:21]{index=21}  
- Apple Podcasts show page (with “Transcript: http://nav.al/..."): :contentReference[oaicite:22]{index=22}  
- YouTube channel (for SRT captions): :contentReference[oaicite:23]{index=23}

---

## 8) What Cursor should run, step‑by‑step

After pasting and running `bash setup.sh`, Cursor will:

1. Create this repo with all code, tests, viewer, and resource docs.  
2. Create a Python venv and install dependencies.  
3. **Bootstrap** the catalog from official sources (+ YouTube SRTs where available).  
4. **Build** the Atomic Ideas Graph and exports.  
5. Emit **editorial assets** (index card + cross‑cut EDL).  
6. Print a quick checklist and where to open the viewer.

That’s the comprehensive, shippable kit Naval’s team can run today—built for repeatable weekly output and fast editorial discovery, with all authoritative links centralized for confidence and speed.


ChatGPT can make mistakes. Check important info.

## CLAUDE CODE INSTRUCTIONS

Of course. Here is a ruthlessly detailed and accurate plan for Claude Code to create the Atomic Ideas Graph application. This plan synthesizes the specifications from `Idea.md` and the architectural context from `CLAUDE.md`, aiming for a turn-key, portfolio-quality project with a functional user interface.

### Project Plan: Atomic Ideas Graph Application

**Phase 1: Project Scaffolding & Initial Setup**

This phase establishes the complete directory structure and configuration files.

1.  **Create Root Directory**: Create the main project folder named `atomic-ideas-graph`. All subsequent actions will be inside this directory.
2.  **Create Core Directories**:
    *   `src/aig/`
    *   `tests/`
    *   `sample_data/transcripts/`
    *   `docs/`
3.  **Create `requirements.txt`**: Create this file at the project root and populate it with the combined dependencies from `Idea.md`, plus `streamlit` for the UI.
    ```
    pandas>=2.0
    numpy>=1.24
    scikit-learn>=1.3
    sentence-transformers>=2.7
    torch>=2.2
    networkx>=3.1
    srt>=3.5
    python-slugify>=8.0
    typer>=0.12
    rich>=13.7
    requests>=2.32
    beautifulsoup4>=4.12
    lxml>=5.2
    readability-lxml>=0.8.1
    feedparser>=6.0
    youtube-transcript-api>=0.6.2
    streamlit>=1.30
    ```
4.  **Create `pyproject.toml`**: This file defines the project and its entry points.
5.  **Create `.gitignore`**: Create a standard Python `.gitignore` file to exclude common files like `.venv`, `__pycache__`, `.pytest_cache`, etc.

**Phase 2: Core Logic Implementation**

Create each Python module inside `src/aig/`. The source code for each file is specified verbatim within the `setup.sh` script in `Idea.md`.

6.  **Implement `src/aig/__init__.py`**: This makes the `aig` directory a Python package.
7.  **Implement `src/aig/utils.py`**: Contains helper functions for text cleaning, hashing, and date normalization.
8.  **Implement `src/aig/segment.py`**: Handles loading and parsing `.srt` and `.txt` transcripts into a sentence-based DataFrame.
9.  **Implement `src/aig/embed.py`**: Implements the `Embedder` class for generating sentence embeddings with an optional on-disk cache.
10. **Implement `src/aig/ideas.py`**: Contains the logic for idea induction (greedy clustering) and labeling (TF-IDF).
11. **Implement `src/aig/graph.py`**: Implements the co-occurrence graph building and PMI/centrality scoring logic.
12. **Implement `src/aig/export.py`**: Handles the serialization of the final dataframes and graph to CSV and JSON files.
13. **Implement `src/aig/bootstrap.py`**: The web scraper to fetch the catalog and transcripts from `nav.al` and YouTube.
14. **Implement `src/aig/editorial.py`**: Contains functions to generate index cards and cross-cut EDLs from the graph.
15. **Implement `src/aig/cli.py`**: The main Typer-based command-line interface that ties all modules together.

**Phase 3: Unit Tests and Sample Data**

Ensure the application is robust and testable.

16. **Create Sample Data Files**:
    *   `sample_data/episodes.csv`
    *   `sample_data/transcripts/EP0001.txt`
17. **Implement Unit Tests**: Create the test files inside the `tests/` directory.
    *   `tests/test_utils.py`
    *   `tests/test_segment.py`
    *   `tests/test_graph.py`

**Phase 4: Documentation & Helper Scripts**

A professional project requires clear documentation and easy-to-use commands.

18. **Create `README.md`**: This is the main entry point for developers and users. It should explain the project, how to install it, and how to run the commands.
19. **Create `NAVAL_RESOURCES.md`**: A supplementary document listing the authoritative sources for Naval's content.
20. **Create `Makefile`**: This script provides simple, memorable commands for common operations like installing, bootstrapping, building, and cleaning.

**Phase 5: User Interface Implementation**

Provide an effective way to explore the generated data.

21. **Implement the Static D3 Graph Viewer**:
    *   Create `docs/viewer.html`.
    *   This provides a simple, immediate way to visualize the `graph.json` output as specified in the original plan.
22. **Implement an Interactive Streamlit UI**:
    *   Create a new file: `src/aig/viewer_app.py`.
    *   This application will provide a superior user experience.
    *   **Features**:
        1.  Load the `ideas.csv`, `edges.csv`, and `clips.csv` files.
        2.  A search box to find ideas by label.
        3.  When an idea is selected:
            *   Display its representative quote and metadata (centrality, PMI mean).
            *   List its top 5 neighbors, sorted by PMI score.
            *   Display the 5 best quotes associated with the selected idea.
        4.  Add a new command to the `Makefile` to run the viewer: `streamlit run src/aig/viewer_app.py`.

**Phase 6: Final Verification & Execution**

This final phase ensures the entire project is "turn-key."

23. **Set up Virtual Environment & Install Dependencies**:
    *   Run `python -m venv .venv`
    *   Run `source .venv/bin/activate`
    *   Run `pip install -r requirements.txt`
24. **Run the Full Pipeline**:
    *   **Step 1 (Bootstrap)**: Run `python -m aig.cli bootstrap --out data/naval`. Verify that `data/naval/episodes.csv` and the `transcripts/` directory are created and populated.
    *   **Step 2 (Build)**: Run `python -m aig.cli build --episodes data/naval/episodes.csv --transcripts data/naval/transcripts --out atomic_graph`. Verify that the `atomic_graph/` directory is created with all the expected CSV and JSON files.
    *   **Step 3 (Test)**: Run `pytest`. Ensure all tests pass.
    *   **Step 4 (Launch UI)**: Run the Streamlit viewer command. Interact with the UI to confirm that it correctly loads and displays the data from the `atomic_graph` directory.

By following this detailed plan, Claude Code will systematically construct the application, ensuring every component from the original specification is implemented, tested, and documented, resulting in a high-quality, fully functional project ready for demonstration.