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

def select_best_quotes(clips_df: pd.DataFrame, idea_ids: List[str], n: int = 5, 
                       context_seconds: float = 0) -> pd.DataFrame:
    """
    Select best quotes with optional context window.
    
    Args:
        clips_df: DataFrame with clips
        idea_ids: List of idea IDs to select quotes from
        n: Number of quotes to select
        context_seconds: Seconds of context to include (0 = no context)
    
    Returns:
        DataFrame with selected quotes and optional context
    """
    subset = clips_df[clips_df["idea_id"].isin(idea_ids)].copy()
    if subset.empty:
        return subset
    
    # Original scoring based on ideal length
    subset["qlen"] = subset["quote"].str.len().clip(1, 500)
    subset["score"] = -((subset["qlen"] - 140.0).abs())
    
    # Sort and select top n
    best_quotes = subset.sort_values(["score"]).head(n).copy()
    
    # Add context if requested
    if context_seconds > 0 and not best_quotes.empty:
        # Add context fields
        best_quotes["context_before"] = ""
        best_quotes["context_after"] = ""
        
        for idx, row in best_quotes.iterrows():
            episode_id = row["episode_id"]
            start_s = row["start_s"]
            end_s = row["end_s"]
            
            # Find adjacent clips from same episode within context window
            episode_clips = clips_df[
                (clips_df["episode_id"] == episode_id) & 
                (clips_df.index != idx)
            ].copy()
            
            if not episode_clips.empty:
                # Find clips before (within context_seconds)
                before_clips = episode_clips[
                    (episode_clips["end_s"] <= start_s) & 
                    (episode_clips["end_s"] >= start_s - context_seconds)
                ].sort_values("end_s", ascending=False)
                
                if not before_clips.empty:
                    # Take closest clip before
                    context_before = before_clips.iloc[0]["quote"]
                    best_quotes.at[idx, "context_before"] = context_before
                
                # Find clips after (within context_seconds)
                after_clips = episode_clips[
                    (episode_clips["start_s"] >= end_s) & 
                    (episode_clips["start_s"] <= end_s + context_seconds)
                ].sort_values("start_s")
                
                if not after_clips.empty:
                    # Take closest clip after
                    context_after = after_clips.iloc[0]["quote"]
                    best_quotes.at[idx, "context_after"] = context_after
    
    return best_quotes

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
        lines.append(f"- \"{r['quote']}\" — {r['episode_id']} @ {int(r['start_s'])}s  (`{r['idea_id']}`)")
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