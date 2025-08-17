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
from .bootstrap import fetch_catalog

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

if __name__ == "__main__":
    app()