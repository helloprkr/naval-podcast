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