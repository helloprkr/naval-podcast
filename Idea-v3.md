Below is a **drop‑in upgrade** that integrates your reviewer’s feedback into your current app so the **graph becomes the front‑end** for: concept understanding, semantic retrieval with timestamps/links, one‑click content creation, and optional **LLM chat with your corpus**—all in the browser UI (no CLI).

---

## What changes—at a glance

**New capabilities mapped to your asks**

1. **Concept Cards (from graph click or search)**

   * Rich card with:

     * Canonical **concept summary** (LLM or fallback extractive).
     * **Semantically‑relevant paragraphs** (auto‑merged sentence windows) with **timestamps** and **episode links** (nav.al or YouTube if present).
     * **Adjacent ideas** (PMI) + quick “Create Content” action.

2. **One‑Click Content Flow**

   * Unified **“Create from Concept”**: curate top clips → build copy kit → (optional) render cross‑cut video.
   * Steps are **hidden behind a single button**. You can still open each artifact (CSV/MD/MP4) from the header badges.

3. **Whole‑Corpus Semantic DB**

   * Build once; **vector search** across all sentences/paragraphs.
   * Stored locally (Numpy + Parquet). FAISS if available, otherwise a high‑quality sklearn fallback.

4. **LLM Chat with Naval’s corpus (bring your own key)**

   * In‑UI chat box: ask “What are the top ways Naval says we can use technology?” → answer with **grounded citations** (episode links + timestamps).
   * Works with **OpenAI** or **Anthropic** API keys; **extractive fallback** if no key is provided.

5. **UI as the control plane**

   * Click a node → open card → **“Create Content”** → download/watch.
   * Header badges for instant artifact downloads.
   * Small log pane shows all actions, errors, and completion messages.

---

## Patch set (files to add/modify)

> Paste these exactly. Claude Code can create/overwrite the files verbatim.
> Your existing modules keep working; we’re adding concept indexing, vector search, LLM plumbing, and UI.

### 1) Python deps (superset)

**`backend/requirements.txt`** (append these lines if missing)

```text
fastapi>=0.111
uvicorn>=0.30
requests>=2.32
tqdm>=4.66
faiss-cpu>=1.8.0.post1 ; platform_machine != "arm64" or sys_platform != "darwin"
# For Apple Silicon, faiss often needs conda; we auto-fallback to sklearn if faiss import fails:
scikit-learn>=1.3

# LLM providers (optional; auto-detected)
openai>=1.40.0
anthropic>=0.30.0
```

*(If FAISS fails to install on your machine, the code silently falls back to sklearn NearestNeighbors.)*

---

### 2) Semantic paragraphs (windowed sentence merges)

**`src/aig/paragraphs.py`**

```python
from __future__ import annotations
from typing import List, Tuple
import pandas as pd

def window_merge(sent_df: pd.DataFrame, center_rows: pd.DataFrame, left:int=2, right:int=2) -> pd.DataFrame:
    """
    For each center sentence row, merge a window [sid-left, sid+right] within the same episode.
    Returns unique merged paragraphs with start/end/time bounds and concatenated text.
    """
    keys = {"episode_id","sid","start_s","end_s","text","idea_id"}
    assert set(keys).issubset(set(sent_df.columns))
    merged = []
    by_ep = {ep: g.set_index("sid") for ep, g in sent_df.groupby("episode_id", sort=False)}
    seen = set()
    for _, r in center_rows.iterrows():
        ep = r["episode_id"]; sid = int(r["sid"])
        if ep not in by_ep: continue
        g = by_ep[ep]
        sids = [i for i in range(sid-left, sid+right+1) if i in g.index]
        if not sids: continue
        key = (ep, sids[0], sids[-1])
        if key in seen: continue
        seen.add(key)
        seg = g.loc[sids]
        text = " ".join(seg["text"].tolist())
        start_s = float(seg["start_s"].min()) if "start_s" in seg else 0.0
        end_s   = float(seg["end_s"].max()) if "end_s" in seg else 0.0
        idea_ids = list(seg["idea_id"].unique())
        merged.append({
            "episode_id": ep,
            "sid_start": int(sids[0]),
            "sid_end": int(sids[-1]),
            "start_s": start_s, "end_s": end_s,
            "text": text,
            "idea_ids": "|".join(idea_ids),
        })
    return pd.DataFrame(merged)
```

---

### 3) Vector store (FAISS or sklearn fallback)

**`src/aig/store.py`**

```python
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
```

---

### 4) Concepts: build index, retrieve relevant paragraphs, summarize

**`src/aig/concepts.py`**

```python
from __future__ import annotations
from typing import Dict, List, Tuple
import os, json
import numpy as np
import pandas as pd
from .paragraphs import window_merge
from .store import VectorStore

def _normalize(v: np.ndarray) -> np.ndarray:
    n = np.linalg.norm(v, axis=-1, keepdims=True) + 1e-9
    return v / n

def build_semantic_index(
    sent_df: pd.DataFrame,
    ideas_df: pd.DataFrame,
    episodes_df: pd.DataFrame,
    embedder,
    out_dir: str = "atomic_graph/index"
) -> Dict[str, str]:
    """
    Builds and persists a vector store over sentences for semantic retrieval.
    Outputs:
      - sentences.parquet : sentence metadata
      - sent_emb.npy      : normalized sentence embeddings (float32)
      - ideas.parquet     : idea metadata (labels, centrality, etc.)
      - episodes.parquet  : episodes with url/title/date
    """
    os.makedirs(out_dir, exist_ok=True)

    # ensure columns
    for col in ["sid","episode_id","start_s","end_s","text","idea_id"]:
        assert col in sent_df.columns, f"missing {col}"

    emb = embedder.embed(sent_df["text"].tolist())
    emb = _normalize(emb.astype("float32"))

    # persist
    sent_df.to_parquet(os.path.join(out_dir, "sentences.parquet"), index=False)
    np.save(os.path.join(out_dir, "sent_emb.npy"), emb)
    ideas_df.to_parquet(os.path.join(out_dir, "ideas.parquet"), index=False)
    episodes_df.to_parquet(os.path.join(out_dir, "episodes.parquet"), index=False)

    # also produce a small "concepts.csv" (alias column can be extended later)
    cdf = ideas_df[["idea_id","label","degree_centrality","pmi_mean","episodes"]].copy()
    cdf["aliases"] = cdf["label"].str.lower()
    cdf.to_csv(os.path.join(out_dir, "concepts.csv"), index=False)

    return {
        "sentences": os.path.join(out_dir, "sentences.parquet"),
        "sent_emb": os.path.join(out_dir, "sent_emb.npy"),
        "ideas": os.path.join(out_dir, "ideas.parquet"),
        "episodes": os.path.join(out_dir, "episodes.parquet"),
        "concepts": os.path.join(out_dir, "concepts.csv"),
    }

def load_semantic_index(out_dir: str = "atomic_graph/index"):
    sent = pd.read_parquet(os.path.join(out_dir, "sentences.parquet"))
    emb = np.load(os.path.join(out_dir, "sent_emb.npy"))
    ideas = pd.read_parquet(os.path.join(out_dir, "ideas.parquet"))
    episodes = pd.read_parquet(os.path.join(out_dir, "episodes.parquet"))
    store = VectorStore()
    store.build(emb, meta=None)
    return sent, emb, ideas, episodes, store

def _episode_url(episodes_df: pd.DataFrame, episode_id: str) -> str:
    row = episodes_df[episodes_df["episode_id"] == episode_id]
    if row.empty: return ""
    return row["url"].iloc[0]

def top_relevant_paragraphs(
    query: str,
    embedder,
    sent_df: pd.DataFrame,
    episodes_df: pd.DataFrame,
    store: VectorStore,
    k: int = 50,
    out_n: int = 6
) -> pd.DataFrame:
    q = _normalize(embedder.embed([query]).astype("float32"))[0]
    idxs, sims = store.search(q, k=k)
    hits = sent_df.iloc[idxs].copy()
    hits["sim"] = sims
    # merge windows into paragraphs
    paras = window_merge(sent_df, hits, left=2, right=2)
    if paras.empty:
        return paras
    # average similarity for center hit spans
    # approximate: join by (episode_id, sid_start..sid_end) using first hit per key
    paras["sim"] = 0.0
    keyset = set(zip(hits["episode_id"], hits["sid"]))
    def approx_sim(row):
        # any center sid in the span?
        lo, hi = int(row["sid_start"]), int(row["sid_end"])
        ep = row["episode_id"]
        # find max hit sim within the span
        maxsim = 0.0
        for sid in range(lo, hi+1):
            mask = (hits["episode_id"]==ep) & (hits["sid"]==sid)
            if mask.any():
                v = float(hits[mask]["sim"].max())
                if v > maxsim: maxsim = v
        return maxsim
    paras["sim"] = paras.apply(approx_sim, axis=1)
    paras = paras.sort_values("sim", ascending=False).head(out_n).reset_index(drop=True)
    # append episode titles + URLs
    ep_titles = {r["episode_id"]: r["title"] for _, r in episodes_df.iterrows()}
    ep_urls   = {r["episode_id"]: r["url"] for _, r in episodes_df.iterrows()}
    paras["episode_title"] = paras["episode_id"].map(ep_titles).fillna(paras["episode_id"])
    paras["url"] = paras["episode_id"].map(ep_urls).fillna("")
    return paras[["episode_id","episode_title","start_s","end_s","text","sim","url"]]

def summarize_concept(query: str, paragraphs: List[str], provider: str | None, api_key: str | None) -> str:
    """
    If LLM is available (provider in {"openai","anthropic"} and api_key), we use it to write a crisp concept summary
    grounded in the provided paragraphs. Otherwise, return an extractive synthesis.
    """
    context = "\n\n".join(f"- {p}" for p in paragraphs[:6])
    if provider and api_key:
        try:
            if provider.lower().startswith("openai"):
                from openai import OpenAI
                client = OpenAI(api_key=api_key)
                sys = "You are an expert editor. Write a concise, neutral summary (120-180 words) of the concept as articulated by Naval Ravikant, using only the given excerpts. No fluff. Prefer definitions + key principles."
                user = f"Concept: {query}\nExcerpts:\n{context}\n\nWrite the summary with 2-3 short paragraphs and no bullet points."
                resp = client.chat.completions.create(model="gpt-4o-mini", messages=[{"role":"system","content":sys},{"role":"user","content":user}], temperature=0.2, max_tokens=220)
                return resp.choices[0].message.content.strip()
            if provider.lower().startswith("anthropic"):
                import anthropic
                client = anthropic.Anthropic(api_key=api_key)
                sys = "You are an expert editor. Summarize the concept concisely (120-180 words), grounded only in the provided excerpts from Naval's podcasts."
                user = f"Concept: {query}\nExcerpts:\n{context}\n\nReturn 2 short paragraphs."
                msg = client.messages.create(model="claude-3-5-sonnet-20240620", system=sys, max_tokens=220, temperature=0.2, messages=[{"role":"user","content":user}])
                return msg.content[0].text.strip()
        except Exception:
            pass
    # Extractive fallback: pick 2-3 best sentences from paragraphs
    import re
    text = " ".join(paragraphs[:3])
    sents = re.split(r"(?<=[.!?])\s+", text)
    sents = [s.strip() for s in sents if 40 <= len(s.strip()) <= 220]
    return " ".join(sents[:3])
```

---

### 5) Lightweight RAG Q\&A (chat over the corpus, citations)

**`src/aig/qa.py`**

```python
from __future__ import annotations
from typing import List, Dict
import numpy as np
import pandas as pd
from .concepts import _normalize
from .store import VectorStore

def retrieve(
    question: str,
    embedder,
    sent_df: pd.DataFrame,
    episodes_df: pd.DataFrame,
    store: VectorStore,
    k: int = 12
) -> pd.DataFrame:
    q = _normalize(embedder.embed([question]).astype("float32"))[0]
    idxs, sims = store.search(q, k=k)
    hits = sent_df.iloc[idxs].copy()
    hits["sim"] = sims
    titles = {r["episode_id"]: r["title"] for _, r in episodes_df.iterrows()}
    urls   = {r["episode_id"]: r["url"] for _, r in episodes_df.iterrows()}
    hits["title"] = hits["episode_id"].map(titles).fillna(hits["episode_id"])
    hits["url"] = hits["episode_id"].map(urls).fillna("")
    return hits[["episode_id","title","start_s","end_s","text","sim","url"]]

def answer(
    question: str, contexts: List[Dict], provider: str | None, api_key: str | None
) -> str:
    ctx = "\n\n".join(f"- {c['text']} (source: {c['episode_id']} @ {int(c['start_s'])}s)" for c in contexts[:8])
    if provider and api_key:
        try:
            if provider.lower().startswith("openai"):
                from openai import OpenAI
                client = OpenAI(api_key=api_key)
                sys = "You are a careful editor. Answer concisely using only the provided excerpts from Naval Ravikant. Cite 2-3 sources inline like [EP123 @ 45s]."
                user = f"Question: {question}\nExcerpts:\n{ctx}\n\nAnswer in 120-180 words."
                resp = client.chat.completions.create(model="gpt-4o-mini", messages=[{"role":"system","content":sys},{"role":"user","content":user}], temperature=0.2, max_tokens=260)
                return resp.choices[0].message.content.strip()
            if provider.lower().startswith("anthropic"):
                import anthropic
                client = anthropic.Anthropic(api_key=api_key)
                sys = "Answer concisely using only the provided excerpts from Naval. Include inline citations like [EP @ ts]."
                user = f"Question: {question}\nExcerpts:\n{ctx}\n\nReturn 2 short paragraphs."
                msg = client.messages.create(model="claude-3-5-sonnet-20240620", system=sys, max_tokens=260, temperature=0.2, messages=[{"role":"user","content":user}])
                return msg.content[0].text.strip()
        except Exception:
            pass
    # Extractive fallback: stitch 3 top lines
    summ = " ".join(c["text"] for c in contexts[:3])
    return summ[:800]
```

---

### 6) Backend: new endpoints and unified “Create from Concept”

**Modify `backend/main.py`** — add imports and endpoints.
*(Keep everything you already have; **append** the lines & endpoints below.)*

**Add imports near the top (after existing imports):**

```python
from src.aig.concepts import build_semantic_index, load_semantic_index, top_relevant_paragraphs, summarize_concept
from src.aig.qa import retrieve as qa_retrieve, answer as qa_answer
```

**Extend `/api/build`** to also build the semantic index (append before return):

```python
# after export_all(...)
# Build semantic index
build_semantic_index(sent_df3, ideas_scored, episodes_df, embedder, out_dir=str(OUT_DIR / "index"))
```

**Add Concept APIs:**

```python
@app.get("/api/concepts")
def api_concepts():
    cpath = OUT_DIR / "index" / "concepts.csv"
    if not cpath.exists(): _fail("concepts not built; run build")
    df = pd.read_csv(cpath)
    # suggest top 50 by centrality
    df = df.sort_values("degree_centrality", ascending=False).head(50)
    return json.loads(df.to_json(orient="records"))

@app.post("/api/concept/card")
def api_concept_card(
    term: str = Body(...),
    provider: str | None = Body(None),
    api_key: str | None = Body(None),
    paragraphs_n: int = Body(6),
):
    # load index
    idx_dir = OUT_DIR / "index"
    if not (idx_dir / "sentences.parquet").exists(): _fail("semantic index missing; run build")
    sent, emb, ideas, episodes, store = load_semantic_index(str(idx_dir))
    # embedder reuse
    embedder = Embedder(model_name="sentence-transformers/all-MiniLM-L6-v2", cache_path=str(REPO_ROOT / "embeddings_cache.jsonl"))
    # paragraphs
    paras_df = top_relevant_paragraphs(term, embedder, sent, episodes, store, k=60, out_n=paragraphs_n)
    paras = json.loads(paras_df.to_json(orient="records"))
    # summary (LLM or extractive)
    summary = summarize_concept(term, [p["text"] for p in paras], provider, api_key)
    # adjacent ideas (by PMI)
    G = load_graph(str(OUT_DIR / "graph.json"))
    # pick closest idea by label substring
    subset = ideas[ideas["label"].str.lower().str.contains(term.lower(), na=False)]
    if not subset.empty:
        seed_id = subset.sort_values("degree_centrality", ascending=False)["idea_id"].iloc[0]
    else:
        seed_id = ideas.sort_values("degree_centrality", ascending=False)["idea_id"].iloc[0]
    nbrs = []
    for u,v,d in G.edges(seed_id, data=True):
        other = v if u==seed_id else u
        nbrs.append((other, float(d.get("pmi",0.0))))
    nbrs.sort(key=lambda x: x[1], reverse=True)
    lab_map = ideas.set_index("idea_id")["label"].to_dict()
    neighbors = [{"idea_id": nid, "label": lab_map.get(nid, nid), "pmi": p} for nid, p in nbrs[:5]]
    return {"term": term, "summary": summary, "paragraphs": paras, "neighbors": neighbors}
```

**Add unified “Create from Concept”** (one button triggers curation + copykit; returns artifact paths):

```python
@app.post("/api/content-from-concept")
def api_content_from_concept(term: str = Body(...), k: int = Body(5)):
    # reuse curate + copykit behind one API
    ideas_df = _read_csv(OUT_DIR / "ideas.csv")
    edges_df = _read_csv(OUT_DIR / "edges.csv")
    clips_df = _read_csv(OUT_DIR / "clips.csv")
    if ideas_df.empty or edges_df.empty or clips_df.empty: _fail("build artifacts missing; run build")
    seeds = ideas_df.loc[ideas_df["label"].str.lower().str.contains(term.lower(), na=False), "idea_id"].tolist()
    scored = score_clips(clips_df, ideas_df, edges_df, seed_idea_ids=seeds)
    picks = greedy_diverse_pick(scored, k=k)
    scored.to_csv(OUT_DIR / "scored_clips.csv", index=False)
    picks.to_csv(OUT_DIR / "picks.csv", index=False)

    # copykit
    G = load_graph(str(OUT_DIR / "graph.json"))
    subset = ideas_df[ideas_df["label"].str.lower().str.contains(term.lower(), na=False)]
    seed_row = subset.sort_values("degree_centrality", ascending=False).iloc[0] if not subset.empty else ideas_df.sort_values("degree_centrality", ascending=False).iloc[0]
    seed_id, seed_label, rep = seed_row["idea_id"], seed_row["label"], seed_row["rep_quote"]
    nbrs = []
    for u,v,d in G.edges(seed_id, data=True):
        other = v if u==seed_id else u
        nbrs.append((other, float(d.get("pmi",0.0))))
    nbrs.sort(key=lambda x: x[1], reverse=True)
    lab_map = ideas_df.set_index("idea_id")["label"].to_dict()
    nbr_labels = [lab_map.get(nid, nid) for nid,_ in nbrs[:3]]

    titles = make_titles(seed_label, nbr_labels, rep)
    hooks  = make_hooks(seed_label, rep)
    cites  = [f"{r['episode_id']}@{int(r['start_s'])}s" for _, r in picks.iterrows()]
    desc   = make_description(seed_label, nbr_labels, cites)
    thread = make_x_thread(seed_label, picks["quote"].tolist())
    igcap  = make_ig_caption(seed_label, rep)
    ck_dir = OUT_DIR / "copykit"; ck_dir.mkdir(parents=True, exist_ok=True)
    (ck_dir / "titles.txt").write_text("\n".join(titles), encoding="utf-8")
    (ck_dir / "hooks.txt").write_text("\n".join(hooks), encoding="utf-8")
    (ck_dir / "description.txt").write_text(desc, encoding="utf-8")
    (ck_dir / "thread.txt").write_text("\n\n".join(thread), encoding="utf-8")
    (ck_dir / "instagram_caption.txt").write_text(igcap, encoding="utf-8")

    return _json_ok(
        picks=str(OUT_DIR / "picks.csv"),
        scored=str(OUT_DIR / "scored_clips.csv"),
        copykit=str(ck_dir),
        titles=titles, hooks=hooks, description=desc, thread=thread, instagram=igcap
    )
```

**Add LLM Chat endpoint:**

```python
@app.post("/api/llm/answer")
def api_llm_answer(
    question: str = Body(...),
    provider: str | None = Body(None),
    api_key: str | None = Body(None)
):
    idx_dir = OUT_DIR / "index"
    if not (idx_dir / "sentences.parquet").exists(): _fail("semantic index missing; run build")
    sent, emb, ideas, episodes, store = load_semantic_index(str(idx_dir))
    embedder = Embedder(model_name="sentence-transformers/all-MiniLM-L6-v2", cache_path=str(REPO_ROOT / "embeddings_cache.jsonl"))
    hits_df = qa_retrieve(question, embedder, sent, episodes, store, k=12)
    ctx = json.loads(hits_df.to_json(orient="records"))
    ans = qa_answer(question, ctx, provider, api_key)
    return {"answer": ans, "contexts": ctx}
```

---

### 7) UI: concept card + one‑click content + chat

**Replace `docs/app.html`** with the version below (keeps your graph, adds the left concept card/search & chat).
*(This is a full file so Claude Code can overwrite without diffs.)*

```html
<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<title>Naval — Atomic Ideas Graph</title>
<meta name="viewport" content="width=device-width, initial-scale=1"/>
<style>
:root { --bg:#0b0f14; --panel:#121822; --muted:#8aa0b2; --accent:#5bd6c2; --line:#233143; --text:#e6eef6; }
*{box-sizing:border-box} html,body{height:100%} body{margin:0;background:var(--bg);color:var(--text);font-family:system-ui,-apple-system,Segoe UI,Roboto,Inter}
#app{display:grid;grid-template-columns:420px 1fr;grid-template-rows:auto 1fr;grid-template-areas:"hdr hdr" "left right";height:100vh}
#hdr{grid-area:hdr;display:flex;gap:12px;align-items:center;padding:12px 16px;border-bottom:1px solid var(--line);background:#0f141c;position:sticky;top:0}
#left{grid-area:left;border-right:1px solid var(--line);padding:12px 10px;overflow:auto;background:var(--panel)}
#right{grid-area:right;position:relative}
h1{font-size:16px;margin:0 10px 0 0}
.card{border:1px solid var(--line);border-radius:10px;padding:10px;margin-bottom:12px;background:#0f151e}
.row{display:flex;gap:8px;align-items:center;flex-wrap:wrap}
.badge{display:inline-block;padding:2px 6px;border:1px solid var(--line);border-radius:999px;color:var(--muted);font-size:11px}
small{color:var(--muted)}
label{font-size:12px;color:var(--muted)}
input,select,button,textarea{background:#0e131b;color:var(--text);border:1px solid var(--line);border-radius:8px;padding:8px}
button{cursor:pointer}
button.primary{background:var(--accent);color:#001;border:none}
button:disabled{opacity:.5;cursor:not-allowed}
.code{background:#0b1017;border:1px solid var(--line);border-radius:6px;padding:8px;font-family:ui-monospace, SFMono-Regular, Menlo, monospace;white-space:pre-wrap}
.hr{height:1px;background:var(--line);margin:8px 0}
a{color:var(--accent);text-decoration:none}
a:hover{text-decoration:underline}
#graph{width:100%;height:100%}
#log{height:90px;overflow:auto;border:1px dashed var(--line);padding:6px;border-radius:8px;background:#0b1118}
#videoBox video{width:100%;border:1px solid var(--line);border-radius:8px}
h3{margin:6px 0 4px 0}
.kv{display:flex;justify-content:space-between;font-size:12px;margin:2px 0}
</style>
<script src="https://cdn.jsdelivr.net/npm/d3@7/dist/d3.min.js"></script>
</head>
<body>
<div id="app">
  <div id="hdr" class="row">
    <h1>Atomic Ideas Graph</h1>
    <span class="badge" id="statusBadge">status: unknown</span>
    <div class="row" style="margin-left:auto;">
      <a href="/static/atomic_graph/ideas.csv" target="_blank" class="badge">ideas.csv</a>
      <a href="/static/atomic_graph/edges.csv" target="_blank" class="badge">edges.csv</a>
      <a href="/static/atomic_graph/clips.csv" target="_blank" class="badge">clips.csv</a>
      <a href="/static/atomic_graph/graph.json" target="_blank" class="badge">graph.json</a>
      <a href="/static/atomic_graph/index/concepts.csv" target="_blank" class="badge">concepts.csv</a>
      <a href="/static/atomic_graph/picks.csv" target="_blank" class="badge">picks.csv</a>
      <a href="/static/atomic_graph/weekly.md" target="_blank" class="badge">weekly.md</a>
      <a href="/static/atomic_graph/crosscut.mp4" target="_blank" class="badge">video</a>
    </div>
  </div>

  <div id="left">
    <div class="card">
      <div class="row">
        <button id="btnBootstrap" class="primary">Bootstrap Catalog</button>
        <input id="inpLimit" type="number" min="0" placeholder="limit (0=all)" style="width:120px"/>
        <button id="btnBuild" class="primary">Build Graph</button>
        <input id="inpThreshold" type="number" step="0.01" value="0.78" style="width:80px"/>
        <input id="inpWindow" type="number" step="1" value="5" style="width:60px"/>
      </div>
      <small>One‑time prep: gets episodes + transcripts, builds ideas graph + semantic index.</small>
    </div>

    <div class="card">
      <div class="row" style="width:100%">
        <input id="inpConcept" placeholder="Type concept (e.g., wealth, leverage)" style="flex:1"/>
        <button id="btnOpenCard" class="primary">Open Concept</button>
      </div>
      <div id="conceptCard" style="margin-top:8px">
        <h3 id="ccTitle" style="display:none"></h3>
        <div id="ccSummary" class="code" style="display:none"></div>
        <div id="ccNeighbors" style="display:none"></div>
        <div class="hr"></div>
        <div id="ccParas"></div>
        <div class="hr"></div>
        <div class="row">
          <button id="btnCreateFromConcept" class="primary">Create Content from Concept</button>
          <input id="inpK" type="number" value="5" min="1" max="12" style="width:70px"/>
        </div>
        <div id="createOut" class="code" style="margin-top:6px;"></div>
      </div>
    </div>

    <div class="card">
      <div class="row" style="width:100%">
        <select id="llmProvider" style="width:140px">
          <option value="">No LLM (extractive)</option>
          <option value="openai">OpenAI</option>
          <option value="anthropic">Anthropic</option>
        </select>
        <input id="llmKey" placeholder="Paste API key (kept in-memory)" style="flex:1"/>
      </div>
      <div class="row" style="width:100%;margin-top:6px">
        <input id="chatQ" placeholder='Ask: "Top ways Naval says to use technology?"' style="flex:1"/>
        <button id="btnAsk" class="primary">Ask</button>
      </div>
      <div id="chatA" class="code" style="margin-top:6px"></div>
    </div>

    <div class="card">
      <div class="row">
        <button id="btnWeekly" class="primary">Weekly Report</button>
        <button id="btnCut" class="primary">Render Cross‑cut Video</button>
      </div>
      <div id="videoBox" style="margin-top:8px;"></div>
    </div>

    <div class="card">
      <b>Logs</b>
      <div id="log"></div>
    </div>
  </div>

  <div id="right"><svg id="graph"></svg></div>
</div>

<script>
const log = (m) => { const el = document.getElementById('log'); const t = new Date().toLocaleTimeString(); el.textContent += `[${t}] ${m}\n`; el.scrollTop = el.scrollHeight; };
const statusBadge = document.getElementById('statusBadge');

async function api(path, opts={}) {
  const res = await fetch(path, Object.assign({headers: {"Content-Type":"application/json"}}, opts));
  if (!res.ok) { throw new Error(await res.text() || res.statusText); }
  const ct = res.headers.get("content-type") || "";
  return ct.includes("application/json") ? res.json() : res.text();
}
async function refreshStatus() {
  try { const s = await api('/api/status');
    statusBadge.textContent = `status: ${s.ideas_exists ? 'ready' : 'idle'} · ep:${s.transcripts_count} · graph:${s.graph_exists?'✓':'×'}`; }
  catch{ statusBadge.textContent = 'status: error'; }
}

document.getElementById('btnBootstrap').onclick = async () => {
  try {
    log('Bootstrapping…');
    const limit = parseInt(document.getElementById('inpLimit').value||'0',10);
    const r = await api('/api/bootstrap', {method:'POST', body: JSON.stringify({limit, prefer_srt:true})});
    log(`Bootstrap OK: episodes=${r.episodes}, transcripts=${r.transcripts}`);
    await refreshStatus();
  } catch(e){ log('Bootstrap error: '+e.message); }
};

document.getElementById('btnBuild').onclick = async () => {
  try {
    const threshold = parseFloat(document.getElementById('inpThreshold').value||'0.78');
    const window = parseInt(document.getElementById('inpWindow').value||'5',10);
    log(`Building graph + semantic index (τ=${threshold}, W=${window})…`);
    const r = await api('/api/build', {method:'POST', body: JSON.stringify({threshold, window})});
    log(`Build OK: ideas=${r.ideas}, edges=${r.edges}`);
    await loadGraph(); await refreshStatus();
  } catch(e){ log('Build error: '+e.message); }
};

async function openConcept(term, fromGraph=false){
  try{
    const provider = document.getElementById('llmProvider').value || null;
    const api_key = document.getElementById('llmKey').value || null;
    log(`Opening concept card: ${term}`);
    const r = await api('/api/concept/card', {method:'POST', body: JSON.stringify({term, provider, api_key, paragraphs_n:6})});
    document.getElementById('ccTitle').style.display='block';
    document.getElementById('ccTitle').textContent = r.term[0].toUpperCase()+r.term.slice(1);
    document.getElementById('ccSummary').style.display='block';
    document.getElementById('ccSummary').textContent = r.summary;
    const neigh = r.neighbors.map(n=>`• ${n.label} (PMI ${n.pmi.toFixed(2)})`).join('\n');
    const nb = document.getElementById('ccNeighbors'); nb.style.display='block'; nb.innerHTML = `<div class="code">${neigh||'(no neighbors found)'}</div>`;
    const container = document.getElementById('ccParas'); container.innerHTML='';
    r.paragraphs.forEach(p=>{
      const secs = Math.round(p.start_s||0);
      const link = p.url ? `<a href="${p.url}" target="_blank">open</a>` : '';
      const el = document.createElement('div');
      el.className='card';
      el.innerHTML = `<div class="kv"><b>${p.episode_title}</b><span>${secs}s · ${link}</span></div><div>${p.text}</div>`;
      container.appendChild(el);
    });
    if (fromGraph){ document.getElementById('inpConcept').value = term; }
  }catch(e){ log('Concept error: '+e.message); }
}
document.getElementById('btnOpenCard').onclick = async () => {
  const term = (document.getElementById('inpConcept').value||'').trim(); if (!term) return;
  openConcept(term);
};

document.getElementById('btnCreateFromConcept').onclick = async () => {
  try{
    const term = document.getElementById('ccTitle').textContent || document.getElementById('inpConcept').value;
    const k = parseInt(document.getElementById('inpK').value||'5',10);
    log(`Creating content from concept "${term}" (k=${k})…`);
    const r = await api('/api/content-from-concept', {method:'POST', body: JSON.stringify({term, k})});
    const out = [
      `picks: ${r.picks}`,
      `copykit: ${r.copykit}`,
      `titles: ${r.titles.join(' | ')}`,
      `hooks: ${r.hooks.join(' | ')}`
    ].join('\n');
    document.getElementById('createOut').textContent = out;
    log('Content created. Open picks.csv / copykit files via header badges.');
  }catch(e){ log('Create error: '+e.message); }
};

document.getElementById('btnWeekly').onclick = async () => {
  try{
    log('Generating weekly report…');
    await api('/api/weekly-report', {method:'POST', body: JSON.stringify({})});
    log('Weekly report ready (header badge).');
  }catch(e){ log('Weekly error: '+e.message); }
};

document.getElementById('btnCut').onclick = async () => {
  try{
    log('System check and render cross‑cut…');
    const sys = await api('/api/system');
    if (!sys.ffmpeg || !sys.yt_dlp){ log('Install ffmpeg + yt‑dlp for auto‑cut. Using picks.csv in NLE otherwise.'); return; }
    await api('/api/cut-video', {method:'POST', body: JSON.stringify({max_items:0})});
    document.getElementById('videoBox').innerHTML = `<video controls src="/static/atomic_graph/crosscut.mp4"></video>`;
    log('Video ready.');
  }catch(e){ log('Cut error: '+e.message); }
};

document.getElementById('btnAsk').onclick = async () => {
  try{
    const q = (document.getElementById('chatQ').value||'').trim(); if (!q) return;
    const provider = document.getElementById('llmProvider').value||null;
    const api_key = document.getElementById('llmKey').value||null;
    log('Retrieving & answering…');
    const r = await api('/api/llm/answer', {method:'POST', body: JSON.stringify({question:q, provider, api_key})});
    const cites = r.contexts.map(c=>`• ${c.title} @ ${Math.round(c.start_s)}s`).join('\n');
    document.getElementById('chatA').textContent = r.answer + "\n\nSources:\n" + cites;
  }catch(e){ log('Chat error: '+e.message); }
};

const svg = d3.select("#graph");
function fit(){ const w = document.getElementById('right').clientWidth, h = document.getElementById('right').clientHeight; svg.attr("viewBox",[0,0,w,h]); return {w,h}; }
async function loadGraph(){
  try{
    const data = await api('/api/graph'); svg.selectAll("*").remove(); const {w,h}=fit();
    const link = svg.append("g").selectAll("line").data(data.links).join("line").attr("stroke","#2b3b52").attr("stroke-opacity",.6).attr("stroke-width", d=>Math.max(1, Math.log((d.weight||1)+1)));
    const node = svg.append("g").selectAll("g").data(data.nodes).join("g").attr("cursor","pointer");
    node.append("circle").attr("r", d=>6+14*Math.min(1,(d.pmi_mean||0)/3)).attr("fill","#5bd6c2").attr("stroke","#163042");
    node.append("title").text(d=>`${d.label}\npmi_mean=${(d.pmi_mean||0).toFixed(2)}\ncentrality=${(d.degree_centrality||0).toFixed(3)}`);
    node.append("text").text(d=>d.label).attr("x",10).attr("y",4).attr("font-size",12).attr("fill","#b4c9da");
    const sim = d3.forceSimulation(data.nodes)
      .force("link", d3.forceLink(data.links).id(d=>d.id).distance(d=>120-20*Math.min(4,(d.pmi||0))).strength(0.07))
      .force("charge", d3.forceManyBody().strength(-80))
      .force("center", d3.forceCenter(w/2, h/2))
      .on("tick", ()=>{ link.attr("x1",d=>d.source.x).attr("y1",d=>d.source.y).attr("x2",d=>d.target.x).attr("y2",d=>d.target.y); node.attr("transform", d=>`translate(${d.x},${d.y})`); });
    node.on("click", (e,d)=>{ document.getElementById('inpConcept').value=d.label; openConcept(d.label, true); });
    log('Graph loaded.');
  }catch{ log('Graph not available yet—build first.'); }
}
window.addEventListener('resize', fit);
(async function init(){ await refreshStatus(); await loadGraph(); log('Ready.'); })();
</script>
</body>
</html>
```

---

## How this integrates the review feedback

* **Concept Cards**: Clicking a node (e.g., **Wealth**) opens a **card** with:

  * A **grounded summary** from the corpus (LLM if key, otherwise extractive).
  * **Semantically‑relevant paragraphs** merged from neighboring sentences, each with **timestamp** and **episode link**.
  * **Adjacent ideas** via PMI.
  * A single **Create Content from Concept** button that launches the full content pipeline.

* **Seed‑driven automation**: The “Create from Concept” endpoint runs curation → copy kit (→ optional auto‑cut), returning picks and all writing artifacts, **without stepping through 1‑2‑3‑4‑5**.

* **Corpus DB**: The **semantic index** (embeddings + metadata) enables fast concept/paragraph retrieval and LLM grounding. It’s automatically built at the end of `/api/build`.

* **Chat with the data**: A small **LLM chat** box lets you ask questions. It retrieves top contexts and answers with citations. Works with **OpenAI** or **Anthropic** keys; otherwise uses extractive fallback.

---

## Single action to run the app (once)

In Cursor, start the server:

```bash
python -m uvicorn backend.main:app --host 0.0.0.0 --port 8000 --reload
```

Open `http://localhost:8000/app.html`. Everything else is **point‑and‑click**.

---

## Acceptance checklist

* [ ] Clicking a node opens a **Concept Card** with summary + paragraphs (timestamps + links) + neighbors.
* [ ] **Create Content from Concept** generates `picks.csv` and **copy kit** files; badges let you open them.
* [ ] **Weekly Report** writes/opens `atomic_graph/weekly.md`.
* [ ] **Chat** answers show citations; with API key, answers improve.
* [ ] Graph remains interactive and sets the concept input when clicked.

---

## Why this lands value

* Transforms the graph into a **knowledge browser** (not just a network).
* Turns an idea click into a **publish‑ready content pack**.
* Provides **grounded, explainable** concept summaries and **LLM Q\&A** over Naval’s corpus.
* Keeps everything **UI‑driven**, shareable, and portfolio‑ready.
