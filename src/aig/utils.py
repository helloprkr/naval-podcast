import hashlib
import math
import os
import re
from datetime import datetime
from typing import Iterable, List, Tuple

try:
    from slugify import slugify as _slugify
except Exception:
    _slugify = None

ISO_FMT = "%Y-%m-%d"

def iso(date_str: str) -> str:
    """Normalize to YYYY-MM-DD; pass-through if already ISO."""
    try:
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", date_str):
            return date_str
        # Try common formats including those used by Naval's site
        for fmt in ("%b %d %Y", "%Y/%m/%d", "%m/%d/%Y", "%d/%m/%Y", "%b %d, %Y"):
            try:
                return datetime.strptime(date_str, fmt).strftime(ISO_FMT)
            except Exception:
                pass
        # Fallback: try parse year only
        if re.fullmatch(r"\d{4}", date_str):
            return f"{date_str}-01-01"
    except Exception:
        pass
    return date_str

def clean_text(t: str) -> str:
    # Remove [stage directions] but keep [inaudible]
    t = re.sub(r"\[(?!inaudible).*?\]", "", t, flags=re.IGNORECASE)
    # Collapse whitespace
    t = re.sub(r"\s+", " ", t).strip()
    # Normalize Unicode quotes/dashes lightly
    t = t.replace("\u2019", "'").replace("\u201c", '"').replace("\u201d", '"')
    return t

_SENT_SPLIT = re.compile(r"(?<=[.!?])\s+")

def split_sentences(text: str) -> List[str]:
    return [s.strip() for s in _SENT_SPLIT.split(text) if s and s.strip()]

def hash_md5(text: str) -> str:
    return hashlib.md5(text.encode("utf-8")).hexdigest()

def slugify_label(label: str) -> str:
    base = label.lower().strip()
    base = re.sub(r"[^a-z0-9\s\-_/]", "", base)
    base = re.sub(r"[\s_/]+", "-", base).strip("-")
    if _slugify:
        try:
            base = _slugify(label)
        except Exception:
            pass
    if not base:
        base = "idea"
    return base

def normalize(v):
    import numpy as np
    n = np.linalg.norm(v)
    if n == 0:
        return v
    return v / n

def pair_key(a: str, b: str) -> Tuple[str, str]:
    return (a, b) if a <= b else (b, a)

def ensure_dir(path: str) -> None:
    os.makedirs(path, exist_ok=True)