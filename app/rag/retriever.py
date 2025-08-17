from __future__ import annotations

from typing import Any, Dict, List, Tuple

from app.rag.index import search


def retrieve_context(query: str, k: int = 6) -> str:
    hits = search(query, top_k=k)
    parts = []
    for score, item in hits:
        parts.append(f"[score={score:.3f}] ({item.get('slug')}, {item.get('kind')})\n{item.get('text')[:1200]}")
    return "\n\n".join(parts)


def is_on_topic(query: str, threshold: float = 0.12) -> bool:
    hits = search(query, top_k=1)
    if not hits:
        return False
    return hits[0][0] >= threshold
