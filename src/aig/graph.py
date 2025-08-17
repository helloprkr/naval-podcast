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