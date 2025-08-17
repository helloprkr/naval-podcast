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