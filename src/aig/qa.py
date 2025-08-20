from __future__ import annotations
from typing import List, Dict
import numpy as np
import pandas as pd
from .concepts import _normalize
from .store import VectorStore

def retrieve(
    question: str,
    embedder,
    sent_df: pd.DataFrame,
    episodes_df: pd.DataFrame,
    store: VectorStore,
    k: int = 12
) -> pd.DataFrame:
    q = _normalize(embedder.embed([question]).astype("float32"))[0]
    idxs, sims = store.search(q, k=k)
    hits = sent_df.iloc[idxs].copy()
    hits["sim"] = sims
    titles = {r["episode_id"]: r["title"] for _, r in episodes_df.iterrows()}
    urls   = {r["episode_id"]: r["url"] for _, r in episodes_df.iterrows()}
    hits["title"] = hits["episode_id"].map(titles).fillna(hits["episode_id"])
    hits["url"] = hits["episode_id"].map(urls).fillna("")
    return hits[["episode_id","title","start_s","end_s","text","sim","url"]]

def answer(
    question: str, contexts: List[Dict], provider: str | None, api_key: str | None
) -> str:
    ctx = "\n\n".join(f"- {c['text']} (source: {c['episode_id']} @ {int(c['start_s'])}s)" for c in contexts[:8])
    if provider and api_key:
        try:
            if provider.lower().startswith("openai"):
                from openai import OpenAI
                client = OpenAI(api_key=api_key)
                sys = "You are a careful editor. Answer concisely using only the provided excerpts from Naval Ravikant. Cite 2-3 sources inline like [EP123 @ 45s]."
                user = f"Question: {question}\nExcerpts:\n{ctx}\n\nAnswer in 120-180 words."
                resp = client.chat.completions.create(model="gpt-4o-mini", messages=[{"role":"system","content":sys},{"role":"user","content":user}], temperature=0.2, max_tokens=260)
                return resp.choices[0].message.content.strip()
            elif provider.lower().startswith("anthropic"):
                import anthropic
                client = anthropic.Anthropic(api_key=api_key)
                sys = "Answer concisely using only the provided excerpts from Naval. Include inline citations like [EP @ ts]."
                user = f"Question: {question}\nExcerpts:\n{ctx}\n\nReturn 2 short paragraphs."
                msg = client.messages.create(model="claude-3-5-sonnet-20240620", system=sys, max_tokens=260, temperature=0.2, messages=[{"role":"user","content":user}])
                return msg.content[0].text.strip()
            elif provider.lower().startswith("ollama"):
                import ollama
                sys = "You are a careful editor. Answer concisely using only the provided excerpts from Naval Ravikant. Cite 2-3 sources inline like [EP123 @ 45s]."
                user = f"Question: {question}\nExcerpts:\n{ctx}\n\nAnswer in 120-180 words."
                # For Ollama, we'll use a default model or the one specified in api_key (model name)
                model = api_key if api_key else "llama3.1"
                resp = ollama.chat(
                    model=model,
                    messages=[
                        {"role": "system", "content": sys},
                        {"role": "user", "content": user}
                    ],
                    options={"temperature": 0.2, "num_predict": 260}
                )
                return resp['message']['content'].strip()
        except Exception:
            pass
    # Extractive fallback: stitch 3 top lines
    summ = " ".join(c["text"] for c in contexts[:3])
    return summ[:800]