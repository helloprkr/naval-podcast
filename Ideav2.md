Below is a **single, exhaustive build‑out spec** that Claude Code can follow to turn your repo into a **UI‑first editorial engine**. It keeps your working pipeline, adds a **FastAPI backend** that exposes every step as HTTP endpoints, and replaces the minimalist D3 viewer with a **full control panel** (all actions driven from the browser; no CLI). The UI remains a simple static HTML+JS app served by the backend, so you can share a single URL as your portfolio piece.

> Current repo already contains the core AIG modules + D3 viewer + readmes; we are adding a UI front‑end and web API without changing your pipeline semantics. ([GitHub][1])

---

## Top‑level plan

* **Keep** your existing Python modules under `src/aig` (idea induction, PMI, export, bootstrap, curation, copykit, assets, report).
* **Add** a web server: `backend/main.py` (FastAPI) that wraps the pipeline as REST.
* **Replace** the static viewer with a full **browser UI**: `docs/app.html` (D3 graph + control panel).
* **Serve** everything from one process: `uvicorn backend.main:app` → browse to `http://localhost:8000/`.

Result: From the UI you can **Bootstrap → Build → Curate → CopyKit → (Optional) Cut Video → Review Weekly Report → Download/Share**—with visual graph exploration.

---

## Repository structure (after this change)

```
naval-podcast/
├─ backend/
│  ├─ main.py                 # FastAPI app + endpoints + static server
│  └─ requirements.txt        # web + pipeline deps (superset of root reqs)
├─ docs/
│  └─ app.html                # Full UI: graph + control panel (replaces bare viewer)
├─ src/aig/                   # (keep your existing AIG modules as-is)
├─ atomic_graph/              # outputs (created by the app)
├─ data/naval/                # bootstrapped catalog (created by the app)
└─ README.md / TECHNICAL_README.md ...
```

> **Claude Code action**: create/overwrite the files exactly as below.

---

## 1) Backend (FastAPI) — `backend/main.py`

```python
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
from src.aig.curation import score_clips, greedy_diverse_pick
from src.aig.copykit import make_titles, make_hooks, make_description, make_x_thread, make_ig_caption
from src.aig.assets import download_media, ffmpeg_cutlist
from src.aig.report import weekly_report as _weekly_report

app = FastAPI(title="Naval Atomic Ideas Graph API")

# serve docs/ (UI) at /
app.mount("/", StaticFiles(directory=str(DOCS_DIR), html=True), name="ui")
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
    if ideas_df.empty or edges_df.empty or clips_df.empty: _fail("build artifacts missing; run build")
    seeds = ideas_df.loc[ideas_df["label"].str.lower().str.contains(seed.lower(), na=False), "idea_id"].tolist()
    scored = score_clips(clips_df, ideas_df, edges_df, seed_idea_ids=seeds)
    picks = greedy_diverse_pick(scored, k=k)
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
    if ideas_df.empty or picks_df.empty: _fail("need ideas.csv and picks.csv")

    G = load_graph(str(OUT_DIR / "graph.json"))
    subset = ideas_df[ideas_df["label"].str.lower().str.contains(seed.lower(), na=False)]
    seed_row = subset.sort_values("degree_centrality", ascending=False).iloc[0] if not subset.empty else ideas_df.sort_values("degree_centrality", ascending=False).iloc[0]
    seed_id, seed_label, rep = seed_row["idea_id"], seed_row["label"], seed_row["rep_quote"]

    # neighbors by PMI
    nbrs = []
    for u,v,d in G.edges(seed_id, data=True):
        other = v if u == seed_id else u
        nbrs.append((other, float(d.get("pmi", 0.0))))
    nbrs.sort(key=lambda x: x[1], reverse=True)
    ideas_map = ideas_df.set_index("idea_id")["label"].to_dict()
    nbr_labels = [ideas_map.get(nid, nid) for nid,_ in nbrs[:3]]

    titles = make_titles(seed_label, nbr_labels, rep)
    hooks  = make_hooks(seed_label, rep)
    cites  = [f"{r['episode_id']}@{int(r['start_s'])}s" for _, r in picks_df.iterrows()]
    desc   = make_description(seed_label, nbr_labels, cites)
    thread = make_x_thread(seed_label, picks_df["quote"].tolist())
    igcap  = make_ig_caption(seed_label, rep)

    ck_dir = OUT_DIR / "copykit"
    ck_dir.mkdir(parents=True, exist_ok=True)
    (ck_dir / "titles.txt").write_text("\n".join(titles), encoding="utf-8")
    (ck_dir / "hooks.txt").write_text("\n".join(hooks), encoding="utf-8")
    (ck_dir / "description.txt").write_text(desc, encoding="utf-8")
    (ck_dir / "thread.txt").write_text("\n\n".join(thread), encoding="utf-8")
    (ck_dir / "instagram_caption.txt").write_text(igcap, encoding="utf-8")

    return _json_ok(
        titles=titles, hooks=hooks, description=desc, thread=thread, instagram=igcap,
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

# -------- (optional) cut video --------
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
    amap = download_media(str(episodes_csv), str(ASSETS_DIR), max_items=max_items)
    out_mp4 = OUT_DIR / "crosscut.mp4"
    ffmpeg_cutlist(str(edl_csv), amap, str(out_mp4))
    return _json_ok(video=str(out_mp4))

# -------- weekly report --------
@app.post("/api/weekly-report")
def api_weekly_report(prev_ideas_csv: Optional[str] = Body(None)):
    out_md = OUT_DIR / "weekly.md"
    prev = Path(prev_ideas_csv) if prev_ideas_csv else None
    _weekly_report(str(OUT_DIR / "ideas.csv"), str(OUT_DIR / "edges.csv"), str(prev) if (prev and prev.exists()) else None, str(out_md))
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
```

### 1.1 Backend dependencies — `backend/requirements.txt`

```text
fastapi>=0.111
uvicorn>=0.30
pandas>=2.0
numpy>=1.24
scikit-learn>=1.3
sentence-transformers>=2.7
torch>=2.2
networkx>=3.1
srt>=3.5
python-slugify>=8.0
beautifulsoup4>=4.12
lxml>=5.2
readability-lxml>=0.8.1
feedparser>=6.0
youtube-transcript-api>=0.6.2
requests>=2.32
tqdm>=4.66
yt-dlp>=2024.10.22
```

> **Claude Code**: Install these (or make the root `requirements.txt` a superset). Ensure `src/aig` is importable (we added `sys.path.append(REPO_ROOT)` in `main.py`).

---

## 2) UI — `docs/app.html` (graph + full control panel)

This replaces the simple viewer. It uses D3 for the force graph and plain JS `fetch` calls to the API. Every button runs an operation and updates the UI; **no CLI needed**.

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
#app{display:grid;grid-template-columns:360px 1fr;grid-template-rows:auto 1fr;grid-template-areas:"hdr hdr" "left right";height:100vh}
#hdr{grid-area:hdr;display:flex;gap:12px;align-items:center;padding:12px 16px;border-bottom:1px solid var(--line);background:#0f141c;position:sticky;top:0}
#left{grid-area:left;border-right:1px solid var(--line);padding:12px 10px;overflow:auto;background:var(--panel)}
#right{grid-area:right;position:relative}
h1{font-size:16px;margin:0 10px 0 0}
.card{border:1px solid var(--line);border-radius:10px;padding:10px;margin-bottom:12px;background:#0f151e}
.row{display:flex;gap:8px;align-items:center;flex-wrap:wrap}
.label{font-size:12px;color:var(--muted)}
input,select,button,textarea{background:#0e131b;color:var(--text);border:1px solid var(--line);border-radius:8px;padding:8px}
button{cursor:pointer}
button.primary{background:var(--accent);color:#001; border:none}
button:disabled{opacity:.5;cursor:not-allowed}
small{color:var(--muted)}
#graph{width:100%;height:100%}
.badge{display:inline-block;padding:2px 6px;border:1px solid var(--line);border-radius:999px;color:var(--muted);font-size:11px}
.kv{display:flex;justify-content:space-between;font-size:12px;margin:4px 0}
.code{background:#0b1017;border:1px solid var(--line);border-radius:6px;padding:8px;font-family:ui-monospace, SFMono-Regular, Menlo, monospace;white-space:pre-wrap}
.hr{height:1px;background:var(--line);margin:8px 0}
a{color:var(--accent);text-decoration:none}
a:hover{text-decoration:underline}
#log{height:100px;overflow:auto;border:1px dashed var(--line);padding:6px;border-radius:8px;background:#0b1118}
#videoBox video{width:100%;border:1px solid var(--line);border-radius:8px}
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
      <a href="/static/atomic_graph/picks.csv" target="_blank" class="badge">picks.csv</a>
      <a href="/static/atomic_graph/weekly.md" target="_blank" class="badge">weekly.md</a>
      <a href="/static/atomic_graph/crosscut.mp4" target="_blank" class="badge">video</a>
    </div>
  </div>

  <div id="left">
    <div class="card">
      <div class="row">
        <button id="btnBootstrap" class="primary">1) Bootstrap Catalog</button>
        <input id="inpLimit" type="number" min="0" placeholder="limit (0=all)" style="width:120px"/>
      </div>
      <small>Fetch episodes + transcripts from nav.al (+ YouTube SRT if available). Writes to <code>data/naval</code>.</small>
      <div class="hr"></div>
      <div class="row">
        <button id="btnBuild" class="primary">2) Build Graph</button>
        <input id="inpThreshold" type="number" step="0.01" value="0.78" style="width:90px"/>
        <input id="inpWindow" type="number" step="1" value="5" style="width:70px"/>
      </div>
      <small>Induction + PMI + exports to <code>atomic_graph</code>.</small>
    </div>

    <div class="card">
      <div class="row">
        <input id="inpSeed" placeholder="seed idea (e.g., leverage)" style="flex:1"/>
        <input id="inpK" type="number" value="5" min="1" max="12" style="width:70px"/>
        <button id="btnCurate" class="primary">3) Curate Clips</button>
      </div>
      <small>Scores quotes by readability/specificity/PMI/centrality; picks K diverse clips.</small>
      <div id="picksBox" class="code" style="margin-top:8px;">(no picks yet)</div>
    </div>

    <div class="card">
      <div class="row">
        <button id="btnCopyKit" class="primary">4) Generate Copy Kit</button>
      </div>
      <div class="hr"></div>
      <div><b>Titles</b><div id="ckTitles" class="code"></div></div>
      <div><b>Hooks</b><div id="ckHooks" class="code"></div></div>
      <div><b>Description</b><div id="ckDesc" class="code"></div></div>
      <div><b>X Thread</b><div id="ckThread" class="code"></div></div>
      <div><b>IG Caption</b><div id="ckIG" class="code"></div></div>
    </div>

    <div class="card">
      <div class="row">
        <button id="btnCut" class="primary">5) (Optional) Render Cross‑cut Video</button>
      </div>
      <small>Requires system <code>yt-dlp</code> and <code>ffmpeg</code>. Otherwise, use <code>picks.csv</code> in your NLE.</small>
      <div id="videoBox" style="margin-top:8px;"></div>
    </div>

    <div class="card">
      <div class="row">
        <button id="btnWeekly" class="primary">Weekly Report</button>
      </div>
      <div id="weeklyBox" class="code" style="margin-top:8px;"></div>
    </div>

    <div class="card">
      <b>Logs</b>
      <div id="log"></div>
    </div>
  </div>

  <div id="right">
    <svg id="graph"></svg>
  </div>
</div>

<script>
const log = (m) => {
  const el = document.getElementById('log');
  const t = new Date().toLocaleTimeString();
  el.textContent += `[${t}] ${m}\n`;
  el.scrollTop = el.scrollHeight;
};
const statusBadge = document.getElementById('statusBadge');

async function api(path, opts={}) {
  const res = await fetch(path, Object.assign({headers: {"Content-Type":"application/json"}}, opts));
  if (!res.ok) {
    const txt = await res.text();
    throw new Error(txt || res.statusText);
  }
  return res.headers.get("content-type")?.includes("application/json") ? res.json() : res.text();
}

async function refreshStatus() {
  try {
    const s = await api('/api/status');
    statusBadge.textContent = `status: ${s.ideas_exists ? 'ready' : 'idle'} — ideas:${s.ideas_exists?'✓':'×'} edges:${s.edges_exists?'✓':'×'} graph:${s.graph_exists?'✓':'×'}`;
  } catch(e) {
    statusBadge.textContent = 'status: error';
  }
}

document.getElementById('btnBootstrap').onclick = async () => {
  try {
    const limit = parseInt(document.getElementById('inpLimit').value || '0', 10);
    log('Bootstrapping catalog…');
    const res = await api('/api/bootstrap', {method:'POST', body: JSON.stringify({limit, prefer_srt:true})});
    log(`Bootstrap done: episodes=${res.episodes}, transcripts=${res.transcripts}`);
    await refreshStatus();
  } catch(e) { log('Bootstrap error: ' + e.message); }
};

document.getElementById('btnBuild').onclick = async () => {
  try {
    const threshold = parseFloat(document.getElementById('inpThreshold').value || '0.78');
    const window = parseInt(document.getElementById('inpWindow').value || '5', 10);
    log(`Building graph (τ=${threshold}, W=${window})…`);
    const res = await api('/api/build', {method:'POST', body: JSON.stringify({threshold, window})});
    log(`Build done: sentences=${res.sentences}, ideas=${res.ideas}, edges=${res.edges}`);
    await loadGraph(); await refreshStatus();
  } catch(e) { log('Build error: ' + e.message); }
};

document.getElementById('btnCurate').onclick = async () => {
  try {
    const seed = document.getElementById('inpSeed').value || 'leverage';
    const k = parseInt(document.getElementById('inpK').value || '5', 10);
    log(`Curating around “${seed}” (k=${k})…`);
    const res = await api('/api/curate', {method:'POST', body: JSON.stringify({seed, k})});
    log(`Curate done: scored=${res.scored}, picks=${res.picks}`);
    const picks = await api('/api/picks');
    document.getElementById('picksBox').textContent = picks.map((p,i)=>`${i+1}. ${p.episode_id} @ ${Math.round(p.start_s)}s — ${p.quote}`).join('\n');
  } catch(e) { log('Curate error: ' + e.message); }
};

document.getElementById('btnCopyKit').onclick = async () => {
  try {
    const seed = document.getElementById('inpSeed').value || 'leverage';
    log(`Generating copy kit (seed=${seed})…`);
    const res = await api('/api/copykit', {method:'POST', body: JSON.stringify({seed})});
    document.getElementById('ckTitles').textContent = res.titles.join('\n');
    document.getElementById('ckHooks').textContent = res.hooks.join('\n');
    document.getElementById('ckDesc').textContent = res.description;
    document.getElementById('ckThread').textContent = res.thread.join('\n\n');
    document.getElementById('ckIG').textContent = res.instagram;
    log('Copy kit ready.');
  } catch(e) { log('CopyKit error: ' + e.message); }
};

document.getElementById('btnCut').onclick = async () => {
  try {
    log('System check for yt-dlp & ffmpeg…');
    const sys = await api('/api/system');
    if (!sys.ffmpeg || !sys.yt_dlp) {
      log('Auto-cut not available: install ffmpeg + yt-dlp. Using picks.csv for manual NLE.');
      return;
    }
    log('Rendering cross‑cut video…');
    const res = await api('/api/cut-video', {method:'POST', body: JSON.stringify({max_items:0})});
    const box = document.getElementById('videoBox');
    box.innerHTML = `<video controls src="/static/atomic_graph/crosscut.mp4"></video>`;
    log('Video ready.');
  } catch(e) { log('Cut error: ' + e.message); }
};

document.getElementById('btnWeekly').onclick = async () => {
  try {
    log('Generating weekly report…');
    const res = await api('/api/weekly-report', {method:'POST', body: JSON.stringify({})});
    const txt = await api('/api/download/weekly');
    document.getElementById('weeklyBox').textContent = txt;
    log('Weekly report ready.');
  } catch(e) { log('Weekly error: ' + e.message); }
};

const svg = d3.select("#graph");
function fit() {
  const w = document.getElementById('right').clientWidth;
  const h = document.getElementById('right').clientHeight;
  svg.attr("viewBox", [0,0,w,h]);
  return {w,h};
}

async function loadGraph() {
  try {
    const data = await api('/api/graph');
    svg.selectAll("*").remove();
    const {w,h} = fit();
    const link = svg.append("g").selectAll("line")
      .data(data.links).join("line")
      .attr("stroke", "#2b3b52").attr("stroke-opacity", .6)
      .attr("stroke-width", d=>Math.max(1, Math.log((d.weight||1)+1)));
    const node = svg.append("g").selectAll("g").data(data.nodes).join("g").attr("cursor","pointer");

    node.append("circle")
      .attr("r", d => 6 + 14*Math.min(1, (d.pmi_mean||0)/3))
      .attr("fill", "#5bd6c2").attr("stroke","#163042");

    node.append("title").text(d => `${d.label}\npmi_mean=${(d.pmi_mean||0).toFixed(2)}\ncentrality=${(d.degree_centrality||0).toFixed(3)}`);

    node.append("text").text(d=>d.label).attr("x", 10).attr("y", 4)
      .attr("font-size", 12).attr("fill", "#b4c9da");

    const sim = d3.forceSimulation(data.nodes)
      .force("link", d3.forceLink(data.links).id(d=>d.id).distance(d => 120 - 20*Math.min(4,(d.pmi||0))).strength(0.07))
      .force("charge", d3.forceManyBody().strength(-80))
      .force("center", d3.forceCenter(w/2, h/2))
      .on("tick", () => {
        link.attr("x1", d=>d.source.x).attr("y1", d=>d.source.y).attr("x2", d=>d.target.x).attr("y2", d=>d.target.y);
        node.attr("transform", d=>`translate(${d.x},${d.y})`);
      });

    node.on("click", (e,d) => {
      document.getElementById('inpSeed').value = d.label;
      log(`Seed set to “${d.label}” from graph click.`);
    });
    log('Graph loaded.');
  } catch(e) {
    log('Graph not available yet. Build first.');
  }
}

window.addEventListener('resize', () => { fit(); });
(async function init(){
  await refreshStatus();
  await loadGraph();
  log('Ready.');
})();
</script>
</body>
</html>
```

**What’s in the UI:**

* Buttons for each pipeline step (Bootstrap, Build, Curate, CopyKit, Cut Video, Weekly Report).
* A **seed** input and **K** control for curation.
* A **D3 graph** you can click—clicking a node sets the seed.
* **Download badges** for CSV/JSON/MD/video.
* A simple **log panel** that records each action.

---

## 3) Wire up the web server from Cursor (no CLI expertise required)

Claude Code should add a run configuration in Cursor to start the app:

* **Start server** (one‑liner):
  `python -m uvicorn backend.main:app --host 0.0.0.0 --port 8000 --reload`

* **Open UI**: visit `http://localhost:8000/app.html` (root `/` also serves docs, but `app.html` is explicit).
  All operations are triggered from the UI buttons—no terminal interaction needed.

*(If Cursor asks “what to run”, give it the uvicorn line above once; after that, you can ignore the terminal and use the browser UI only.)*

---

## 4) Expected user flow (fully UI‑driven)

1. **Open** `http://localhost:8000/app.html`
2. Click **“Bootstrap Catalog”** → pulls `episodes.csv` + transcripts into `data/naval/…`
3. Click **“Build Graph”** → produces `atomic_graph/{ideas,edges,clips,graph.json}` (graph refreshes)
4. Enter seed (e.g., **leverage**) → click **“Curate Clips”** → shows top picks and writes `picks.csv`
5. Click **“Generate Copy Kit”** → shows titles, hooks, description, thread, IG caption (also written to `atomic_graph/copykit/`)
6. *(Optional)* **“Render Cross‑cut Video”** → if `yt-dlp` and `ffmpeg` present, produces `atomic_graph/crosscut.mp4` and shows a video player
7. **“Weekly Report”** → writes `atomic_graph/weekly.md` and displays it
8. Use the badges in the header to **download/share** any artifact

---

## 5) Notes on dependencies & fallbacks

* The UI invokes **bootstrap/build/curate/copykit** with no external tools.
* **Auto‑cut** video requires `yt-dlp` and `ffmpeg` on your system. The UI checks and logs if missing; if not present, just use **picks.csv** in your NLE (Descript/Premiere).
* Everything else runs purely in Python.

---

## 6) Quality targets encoded in the flow

* **Curation**: balances readability, specificity, adjacency PMI, centrality, and length suitability (short/medium).
* **Diversity**: greedy selection avoids time collisions and spreads across episodes.
* **Copy kit**: generates 3 titles, 5 hooks, a long description with citations, an X thread, and an IG caption.
* **Weekly report**: surfaces top central ideas, strongest edges, and risers.

---

## 7) What Claude Code needs to create (file list)

* **Create** `backend/main.py` (from section 1).
* **Create** `backend/requirements.txt` (from section 1.1).
* **Create**/overwrite `docs/app.html` (from section 2).
* **Ensure** `src/aig` contains:

  * `bootstrap.py, segment.py, embed.py, ideas.py, graph.py, export.py, editorial.py, utils.py`
  * plus **the new modules** used above (if not already present):
    `curation.py, copykit.py, assets.py, report.py`
* **Run** uvicorn (one‑liner above) and open the UI.

> If any referenced module is missing, copy them from the previous AIG implementation you already integrated (same function names used here). Your current branch shows the `src/aig` structure and docs are already present. ([GitHub][1])

---

## 8) Acceptance checklist (portfolio‑ready)

* [ ] UI loads with graph (after first build) and logs actions.
* [ ] **Bootstrap** completes: `data/naval/episodes.csv` exists, transcripts present.
* [ ] **Build** completes: `atomic_graph/{ideas,edges,clips,graph.json}` generated.
* [ ] **Curate** writes `picks.csv` and fills the picks box.
* [ ] **Copy kit** shows and writes `titles.txt, hooks.txt, description.txt, thread.txt, instagram_caption.txt`.
* [ ] **Weekly report** shows and writes `weekly.md`.
* [ ] *(Optional)* **Video** renders and plays (if ffmpeg/yt-dlp present).
* [ ] Header badges open/download artifacts directly.
* [ ] Clicking nodes sets the seed.
* [ ] You can demo the entire pipeline **without touching a terminal** beyond starting the server.

---

## 9) Why this is valuable (for Naval and team)

* **One URL**: run, curate, copywrite, and export from a clean web UI.
* **Taste encoded**: curation score enforces standalone clarity + thematic coherence.
* **Editorial speed**: weekly cross‑cut (60–120s), plus a publish‑ready copy kit, in minutes.
* **Auditability**: timestamps, edge evidence, and graph context are one click away.
* **Portability**: artifacts are simple files (CSV/JSON/MD/MP4) suitable for any workflow.

---

## 10) Optional next steps (if you want to impress further)

* **Drag‑reorder picks** in the UI; re‑save `picks.csv`.
* **GH Pages**: serve `app.html` against a hosted API; or embed the viewer in a portfolio site.
* **LLM Q\&A**: add a small RAG layer (ideas+clips) to answer “What does Naval say about X?” with citations.

