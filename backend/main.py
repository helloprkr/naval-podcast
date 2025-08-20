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
# Import newly created modules
from src.aig.curation import score_clips, greedy_diverse_pick
from src.aig.copykit import make_titles, make_hooks, make_description, make_x_thread, make_ig_caption
from src.aig.assets import download_media, ffmpeg_cutlist
from src.aig.report import weekly_report as _weekly_report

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
    ideas_df = _read_csv(OUT_DIR / "ideas.csv")
    edges_df = _read_csv(OUT_DIR / "edges.csv")
    clips_df = _read_csv(OUT_DIR / "clips.csv")
    if ideas_df.empty or edges_df.empty or clips_df.empty: 
        _fail("build artifacts missing; run build")
    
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
    ideas_df = _read_csv(OUT_DIR / "ideas.csv")
    picks_df = _read_csv(OUT_DIR / "picks.csv")
    if ideas_df.empty or picks_df.empty:
        _fail("need ideas.csv and picks.csv")
    
    # Load graph for neighbor analysis
    G = load_graph(str(OUT_DIR / "graph.json"))
    
    # Find seed idea
    subset = ideas_df[ideas_df["label"].str.lower().str.contains(seed.lower(), na=False)]
    if subset.empty:
        # Fallback to most central idea
        seed_row = ideas_df.nlargest(1, "degree_centrality").iloc[0]
    else:
        seed_row = subset.nlargest(1, "degree_centrality").iloc[0]
    
    seed_id = seed_row["idea_id"]
    seed_label = seed_row["label"]
    rep_quote = seed_row.get("rep_quote", "")
    
    # Find neighbors by PMI
    nbrs = []
    for u, v, d in G.edges(seed_id, data=True):
        other = v if u == seed_id else u
        nbrs.append((other, float(d.get("pmi", 0.0))))
    nbrs.sort(key=lambda x: x[1], reverse=True)
    
    # Get neighbor labels
    ideas_map = ideas_df.set_index("idea_id")["label"].to_dict()
    nbr_labels = [ideas_map.get(nid, nid) for nid, _ in nbrs[:3]]
    
    # Generate copy kit
    titles = make_titles(seed_label, nbr_labels, rep_quote)
    hooks = make_hooks(seed_label, rep_quote)
    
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
    
    if not current_ideas.exists() or not current_edges.exists():
        _fail("ideas.csv or edges.csv missing; run build first")
    
    # Generate report
    prev = Path(prev_ideas_csv) if prev_ideas_csv else None
    _weekly_report(
        str(current_ideas),
        str(current_edges),
        str(prev) if (prev and prev.exists()) else None,
        str(out_md)
    )
    
    return _json_ok(report=str(out_md))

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
    uvicorn.run(app, host="0.0.0.0", port=8000, reload=True)