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
    If LLM is available (provider in {"openai","anthropic","ollama"} and api_key), we use it to write a crisp concept summary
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
            elif provider.lower().startswith("anthropic"):
                import anthropic
                client = anthropic.Anthropic(api_key=api_key)
                sys = "You are an expert editor. Summarize the concept concisely (120-180 words), grounded only in the provided excerpts from Naval's podcasts."
                user = f"Concept: {query}\nExcerpts:\n{context}\n\nReturn 2 short paragraphs."
                msg = client.messages.create(model="claude-3-5-sonnet-20240620", system=sys, max_tokens=220, temperature=0.2, messages=[{"role":"user","content":user}])
                return msg.content[0].text.strip()
            elif provider.lower().startswith("ollama"):
                import ollama
                sys = "You are an expert editor. Write a concise, neutral summary (120-180 words) of the concept as articulated by Naval Ravikant, using only the given excerpts. No fluff. Prefer definitions + key principles."
                user = f"Concept: {query}\nExcerpts:\n{context}\n\nWrite the summary with 2-3 short paragraphs and no bullet points."
                # For Ollama, we'll use a default model or the one specified in api_key (model name)
                model = api_key if api_key else "llama3.1"
                resp = ollama.chat(
                    model=model,
                    messages=[
                        {"role": "system", "content": sys},
                        {"role": "user", "content": user}
                    ],
                    options={"temperature": 0.2, "num_predict": 220}
                )
                return resp['message']['content'].strip()
        except Exception:
            pass
    # Extractive fallback: pick 2-3 best sentences from paragraphs
    import re
    text = " ".join(paragraphs[:3])
    sents = re.split(r"(?<=[.!?])\s+", text)
    sents = [s.strip() for s in sents if 40 <= len(s.strip()) <= 220]
    return " ".join(sents[:3])