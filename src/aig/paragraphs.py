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