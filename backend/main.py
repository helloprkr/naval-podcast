# backend/main.py
from __future__ import annotations
import os
from pathlib import Path
import shutil
import json
import subprocess
from typing import Any, Dict, List, Optional

import pandas as pd
from fastapi import FastAPI, HTTPException, Body
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware

# ---- project roots & dirs ----
REPO_ROOT = Path(__file__).resolve().parents[1]
DOCS_DIR = REPO_ROOT / "docs"
DATA_DIR = REPO_ROOT / "data" / "naval"
TX_DIR = DATA_DIR / "transcripts"
OUT_DIR = REPO_ROOT / "atomic_graph"
ASSETS_DIR = REPO_ROOT / "assets"

# ensure paths
OUT_DIR.mkdir(parents=True, exist_ok=True)
ASSETS_DIR.mkdir(parents=True, exist_ok=True)
DATA_DIR.mkdir(parents=True, exist_ok=True)
TX_DIR.mkdir(parents=True, exist_ok=True)

# ---- import pipeline modules from src/aig ----
import sys
sys.path.append(str(REPO_ROOT))  # allow 'src' to be importable
from src.aig.bootstrap import fetch_catalog
from src.aig.segment import load_sentences
from src.aig.embed import Embedder
from src.aig.ideas import induce_ideas, finalize_ideas
from src.aig.graph import compute_edges_and_scores
from src.aig.export import export_all
from src.aig.editorial import load_graph, make_index_card_md, make_crosscut_edl
from src.aig.utils import normalize_edges
# Import newly created modules
from src.aig.curation import score_clips, greedy_diverse_pick
from src.aig.copykit import make_titles, make_hooks, make_description, make_x_thread, make_ig_caption
from src.aig.assets import download_media, ffmpeg_cutlist
from src.aig.report import weekly_report as _weekly_report
from src.aig.cards import build_concept_card
from src.aig.concepts import build_semantic_index, load_semantic_index, top_relevant_paragraphs, summarize_concept
from src.aig.qa import retrieve as qa_retrieve, answer as qa_answer

app = FastAPI(title="Naval Atomic Ideas Graph API")

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# serve docs/ (UI) at /
if DOCS_DIR.exists():
    app.mount("/ui", StaticFiles(directory=str(DOCS_DIR), html=True), name="ui")
# also serve generated outputs for easy download/preview
app.mount("/static", StaticFiles(directory=str(REPO_ROOT), html=False), name="static")

def _exists(*paths: Path) -> bool:
    return all(p.exists() for p in paths)

def _fail(msg: str, status: int = 400):
    raise HTTPException(status_code=status, detail=msg)

def _json_ok(**payload):
    return JSONResponse({"ok": True, **payload})

def _read_csv(path: Path) -> pd.DataFrame:
    if not path.exists():
        return pd.DataFrame()
    return pd.read_csv(path)

@app.get("/")
def root():
    """Redirect to the UI"""
    return RedirectResponse(url="/ui/app.html")

@app.get("/docs/viewer.html")
@app.head("/docs/viewer.html")
def redirect_docs_viewer():
    """Redirect /docs/viewer.html to /ui/viewer.html"""
    return RedirectResponse(url="/ui/viewer.html", status_code=301)

@app.get("/docs/app.html")
@app.head("/docs/app.html")
def redirect_docs_app():
    """Redirect /docs/app.html to /ui/app.html"""
    return RedirectResponse(url="/ui/app.html", status_code=301)

@app.get("/api/status")
def api_status():
    return {
        "data_dir": str(DATA_DIR),
        "out_dir": str(OUT_DIR),
        "episodes_csv": str(DATA_DIR / "episodes.csv"),
        "transcripts_count": len(list(TX_DIR.glob("*.srt"))) + len(list(TX_DIR.glob("*.txt"))),
        "ideas_exists": (OUT_DIR / "ideas.csv").exists(),
        "edges_exists": (OUT_DIR / "edges.csv").exists(),
        "graph_exists": (OUT_DIR / "graph.json").exists(),
        "picks_exists": (OUT_DIR / "picks.csv").exists(),
        "copykit_dir": (OUT_DIR / "copykit").exists(),
        "crosscut_mp4": (OUT_DIR / "crosscut.mp4").exists(),
    }

# -------- bootstrap --------
@app.post("/api/bootstrap")
def api_bootstrap(limit: int = Body(0), prefer_srt: bool = Body(True)):
    episodes_df, txdir = fetch_catalog(str(DATA_DIR), limit=limit, prefer_srt=prefer_srt)
    return _json_ok(episodes=len(episodes_df), transcripts=len(list(Path(txdir).glob("*"))))

# -------- build graph --------
@app.post("/api/build")
def api_build(threshold: float = Body(0.78), window: int = Body(5), model_name: str = Body("sentence-transformers/all-MiniLM-L6-v2")):
    episodes_csv = DATA_DIR / "episodes.csv"
    if not episodes_csv.exists():
        _fail("episodes.csv not found; run bootstrap")
    episodes_df = pd.read_csv(episodes_csv)
    sent_df = load_sentences(str(TX_DIR))
    if sent_df.empty:
        _fail("No transcripts in data/naval/transcripts; run bootstrap")
    embedder = Embedder(model_name=model_name, cache_path=str(REPO_ROOT / "embeddings_cache.jsonl"))
    embs = embedder.embed(sent_df["text"].tolist())
    sent_df2 = induce_ideas(sent_df, embs, threshold=threshold)
    ideas_df, sent_df3 = finalize_ideas(sent_df2, episodes_df)
    edges_df, ideas_scored = compute_edges_and_scores(sent_df3, ideas_df, window=window)
    export_all(ideas_scored, edges_df, sent_df3, episodes_df, str(OUT_DIR))
    # Build semantic index
    build_semantic_index(sent_df3, ideas_scored, episodes_df, embedder, out_dir=str(OUT_DIR / "index"))
    return _json_ok(sentences=len(sent_df3), ideas=len(ideas_scored), edges=len(edges_df))

# -------- editorial helpers --------
@app.get("/api/graph")
def api_graph():
    g = OUT_DIR / "graph.json"
    if not g.exists(): _fail("graph.json missing; run build")
    return JSONResponse(json.loads(g.read_text(encoding="utf-8")))

@app.get("/api/ideas")
def api_ideas():
    df = _read_csv(OUT_DIR / "ideas.csv")
    return json.loads(df.to_json(orient="records"))

@app.get("/api/edges")
def api_edges():
    df = _read_csv(OUT_DIR / "edges.csv")
    return json.loads(df.to_json(orient="records"))

@app.get("/api/clips")
def api_clips():
    df = _read_csv(OUT_DIR / "clips.csv")
    return json.loads(df.to_json(orient="records"))

# -------- curate (score + pick) --------
@app.post("/api/curate")
def api_curate(seed: str = Body("leverage"), k: int = Body(5)):
    # Validate input
    if not seed or not isinstance(seed, str):
        raise HTTPException(status_code=400, detail="Seed must be a non-empty string")
    if k <= 0:
        raise HTTPException(status_code=400, detail="k must be a positive integer")
    
    # Load and validate data
    ideas_path = OUT_DIR / "ideas.csv"
    edges_path = OUT_DIR / "edges.csv"
    clips_path = OUT_DIR / "clips.csv"
    
    if not ideas_path.exists():
        raise HTTPException(status_code=404, detail="ideas.csv not found - please run build first")
    if not edges_path.exists():
        raise HTTPException(status_code=404, detail="edges.csv not found - please run build first")
    if not clips_path.exists():
        raise HTTPException(status_code=404, detail="clips.csv not found - please run build first")
    
    ideas_df = _read_csv(ideas_path)
    edges_df = _read_csv(edges_path)
    clips_df = _read_csv(clips_path)
    
    # Validate required columns
    required_idea_cols = ['idea_id', 'label', 'degree_centrality']
    required_clip_cols = ['quote', 'idea_id', 'start_s', 'end_s', 'episode_id']
    
    missing_idea_cols = [col for col in required_idea_cols if col not in ideas_df.columns]
    if missing_idea_cols:
        raise HTTPException(status_code=400, detail=f"ideas.csv missing columns: {missing_idea_cols}")
    
    missing_clip_cols = [col for col in required_clip_cols if col not in clips_df.columns]
    if missing_clip_cols:
        raise HTTPException(status_code=400, detail=f"clips.csv missing columns: {missing_clip_cols}")
    
    # Normalize edges
    try:
        edges_df = normalize_edges(edges_df)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=f"Edge schema error: {str(e)}")
    
    # Find seed idea IDs
    seeds = ideas_df.loc[ideas_df["label"].str.lower().str.contains(seed.lower(), na=False), "idea_id"].tolist()
    if not seeds:
        # Fallback to most central ideas
        seeds = ideas_df.nlargest(3, "degree_centrality")["idea_id"].tolist()
    
    # Score and pick clips
    scored = score_clips(clips_df, ideas_df, edges_df, seed_idea_ids=seeds)
    picks = greedy_diverse_pick(scored, k=k)
    
    # Save results
    scored.to_csv(OUT_DIR / "scored_clips.csv", index=False)
    picks.to_csv(OUT_DIR / "picks.csv", index=False)
    
    return _json_ok(scored=len(scored), picks=len(picks))

@app.get("/api/picks")
def api_picks():
    df = _read_csv(OUT_DIR / "picks.csv")
    return json.loads(df.to_json(orient="records"))

# -------- copy kit --------
@app.post("/api/copykit")
def api_copykit(seed: str = Body("leverage")):
    # Validate files exist
    ideas_path = OUT_DIR / "ideas.csv"
    picks_path = OUT_DIR / "picks.csv"
    graph_path = OUT_DIR / "graph.json"
    
    if not ideas_path.exists():
        raise HTTPException(status_code=404, detail="ideas.csv not found - please run build first")
    if not picks_path.exists():
        raise HTTPException(status_code=404, detail="picks.csv not found - please run curate first")
    if not graph_path.exists():
        raise HTTPException(status_code=404, detail="graph.json not found - please run build first")
    
    ideas_df = _read_csv(ideas_path)
    picks_df = _read_csv(picks_path)
    
    if ideas_df.empty:
        raise HTTPException(status_code=400, detail="ideas.csv is empty")
    if picks_df.empty:
        raise HTTPException(status_code=400, detail="picks.csv is empty - no clips selected")
    
    # Load graph for neighbor analysis
    G = load_graph(str(graph_path))
    
    # Build concept card to get enhanced context
    edges_df = _read_csv(OUT_DIR / "edges.csv")
    clips_df = _read_csv(OUT_DIR / "clips.csv")
    
    try:
        card = build_concept_card(seed, ideas_df, edges_df, clips_df, G)
        if 'error' in card:
            # Fallback to original approach if card fails
            subset = ideas_df[ideas_df["label"].str.lower().str.contains(seed.lower(), na=False)]
            if subset.empty:
                seed_row = ideas_df.nlargest(1, "degree_centrality").iloc[0]
            else:
                seed_row = subset.nlargest(1, "degree_centrality").iloc[0]
            
            seed_id = seed_row["idea_id"]
            seed_label = seed_row["label"]
            rep_quote = seed_row.get("rep_quote", "")
            card_summary = rep_quote
            nbr_labels = []
        else:
            # Use card data for enhanced content
            seed_id = card['idea_id']
            seed_label = card['label']
            card_summary = card['summary']
            
            # Get neighbor labels from card (richer relationships)
            nbr_labels = [n['label'] for n in card.get('neighbors', [])][:3]
            
            # If no neighbors in card, get from graph
            if not nbr_labels:
                ideas_map = ideas_df.set_index("idea_id")["label"].to_dict()
                nbrs = []
                for u, v, d in G.edges(seed_id, data=True):
                    other = v if u == seed_id else u
                    nbrs.append((other, float(d.get("pmi", 0.0))))
                nbrs.sort(key=lambda x: x[1], reverse=True)
                nbr_labels = [ideas_map.get(nid, nid) for nid, _ in nbrs[:3]]
    except:
        # Complete fallback to original approach
        subset = ideas_df[ideas_df["label"].str.lower().str.contains(seed.lower(), na=False)]
        if subset.empty:
            seed_row = ideas_df.nlargest(1, "degree_centrality").iloc[0]
        else:
            seed_row = subset.nlargest(1, "degree_centrality").iloc[0]
        
        seed_id = seed_row["idea_id"]
        seed_label = seed_row["label"]
        rep_quote = seed_row.get("rep_quote", "")
        card_summary = rep_quote
        
        # Get neighbors from graph
        ideas_map = ideas_df.set_index("idea_id")["label"].to_dict()
        nbrs = []
        for u, v, d in G.edges(seed_id, data=True):
            other = v if u == seed_id else u
            nbrs.append((other, float(d.get("pmi", 0.0))))
        nbrs.sort(key=lambda x: x[1], reverse=True)
        nbr_labels = [ideas_map.get(nid, nid) for nid, _ in nbrs[:3]]
    
    # Generate copy kit with enhanced context
    titles = make_titles(seed_label, nbr_labels, card_summary)
    hooks = make_hooks(seed_label, card_summary)
    
    # Create citations from picks
    cites = [f"{r['episode_id']}@{int(r['start_s'])}s" for _, r in picks_df.iterrows()]
    
    desc = make_description(seed_label, nbr_labels, cites)
    thread = make_x_thread(seed_label, picks_df["quote"].tolist())
    igcap = make_ig_caption(seed_label, rep_quote)
    
    # Save to files
    ck_dir = OUT_DIR / "copykit"
    ck_dir.mkdir(parents=True, exist_ok=True)
    (ck_dir / "titles.txt").write_text("\n".join(titles), encoding="utf-8")
    (ck_dir / "hooks.txt").write_text("\n".join(hooks), encoding="utf-8")
    (ck_dir / "description.txt").write_text(desc, encoding="utf-8")
    (ck_dir / "thread.txt").write_text("\n\n".join(thread), encoding="utf-8")
    (ck_dir / "instagram_caption.txt").write_text(igcap, encoding="utf-8")
    
    return _json_ok(
        titles=titles,
        hooks=hooks,
        description=desc,
        thread=thread,
        instagram=igcap,
        copykit_dir=str(ck_dir)
    )

@app.get("/api/copykit")
def api_copykit_get():
    ck_dir = OUT_DIR / "copykit"
    if not ck_dir.exists(): _fail("copykit not generated yet")
    out = {}
    for name in ["titles","hooks","description","thread","instagram_caption"]:
        p = ck_dir / (name + ".txt")
        out[name] = p.read_text(encoding="utf-8") if p.exists() else ""
    return out

# -------- (optional) cut video - PLACEHOLDER --------
def _has(cmd: str) -> bool:
    return shutil.which(cmd) is not None

@app.get("/api/system")
def api_system():
    return {"ffmpeg": _has("ffmpeg"), "yt_dlp": _has("yt-dlp")}

@app.post("/api/cut-video")
def api_cut_video(max_items: int = Body(0)):
    if not _has("yt-dlp"):
        _fail("yt-dlp missing on system; install to enable auto-cut")
    if not _has("ffmpeg"):
        _fail("ffmpeg missing on system; install to enable auto-cut")
    
    episodes_csv = DATA_DIR / "episodes.csv"
    edl_csv = OUT_DIR / "picks.csv"
    
    if not episodes_csv.exists() or not edl_csv.exists():
        _fail("episodes.csv or picks.csv missing; run bootstrap, build, curate first")
    
    # Download media assets
    amap = download_media(str(episodes_csv), str(ASSETS_DIR), max_items=max_items)
    
    # Create cross-cut video
    out_mp4 = OUT_DIR / "crosscut.mp4"
    success = ffmpeg_cutlist(str(edl_csv), amap, str(out_mp4))
    
    if success:
        return _json_ok(video=str(out_mp4))
    else:
        _fail("Failed to create video. Check logs for details.")

# -------- weekly report --------
@app.post("/api/weekly-report")
def api_weekly_report(prev_ideas_csv: Optional[str] = Body(None)):
    out_md = OUT_DIR / "weekly.md"
    
    # Get paths
    current_ideas = OUT_DIR / "ideas.csv"
    current_edges = OUT_DIR / "edges.csv"
    
    # Validate files exist
    if not current_ideas.exists():
        raise HTTPException(status_code=404, detail="ideas.csv not found - please run build first")
    if not current_edges.exists():
        raise HTTPException(status_code=404, detail="edges.csv not found - please run build first")
    
    # Generate report
    prev = Path(prev_ideas_csv) if prev_ideas_csv else None
    _weekly_report(
        str(current_ideas),
        str(current_edges),
        str(prev) if (prev and prev.exists()) else None,
        str(out_md)
    )
    
    return _json_ok(report=str(out_md))

# -------- concept card endpoint --------
@app.post("/api/card")
def api_card(seed: str = Body("leverage")):
    # Validate files exist
    ideas_path = OUT_DIR / "ideas.csv"
    edges_path = OUT_DIR / "edges.csv"
    clips_path = OUT_DIR / "clips.csv"
    graph_path = OUT_DIR / "graph.json"
    
    if not ideas_path.exists():
        raise HTTPException(status_code=404, detail="ideas.csv not found - please run build first")
    if not edges_path.exists():
        raise HTTPException(status_code=404, detail="edges.csv not found - please run build first")
    if not clips_path.exists():
        raise HTTPException(status_code=404, detail="clips.csv not found - please run build first")
    if not graph_path.exists():
        raise HTTPException(status_code=404, detail="graph.json not found - please run build first")
    
    # Load data
    ideas_df = _read_csv(ideas_path)
    edges_df = _read_csv(edges_path)
    clips_df = _read_csv(clips_path)
    G = load_graph(str(graph_path))
    
    # Build concept card
    try:
        card = build_concept_card(seed, ideas_df, edges_df, clips_df, G)
        if 'error' in card:
            raise HTTPException(status_code=404, detail=card['error'])
        return card
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error building concept card: {str(e)}")

# -------- new concept and LLM endpoints --------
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

# -------- convenience download endpoints --------
@app.get("/api/download/{kind}")
def api_download(kind: str):
    mapping = {
        "ideas": OUT_DIR / "ideas.csv",
        "edges": OUT_DIR / "edges.csv",
        "clips": OUT_DIR / "clips.csv",
        "episodes": DATA_DIR / "episodes.csv",
        "picks": OUT_DIR / "picks.csv",
        "scored": OUT_DIR / "scored_clips.csv",
        "graph": OUT_DIR / "graph.json",
        "weekly": OUT_DIR / "weekly.md",
        "video": OUT_DIR / "crosscut.mp4",
    }
    path = mapping.get(kind)
    if not path or not path.exists(): _fail(f"{kind} not found", 404)
    return FileResponse(str(path))

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8042, reload=True)