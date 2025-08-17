from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Dict, List, Tuple

import numpy as np

from app.config import CORPUS_PATH, DATA_DIR, INDEX_PATH, META_PATH
from app.rag.embedder import embed_one, embed_texts


def build_corpus(meta: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Собираем корпус из текстов страниц и pdf."""
    from app.parser.plan_parser import parse_plan
    corpus: List[Dict[str, Any]] = []

    for slug, info in meta.items():
        # 1) Текстовка с сайта (для RAG):
        page_txt = f"Программа: {info['title']}\nURL: {info['url']}\n"\
                   f"Форма: {info.get('study_form')}\nДлительность: {info.get('duration_years')}\n"\
                   f"Язык: {info.get('lang')}\nСтоимость/год: {info.get('cost_per_year_rub')}\n"\
                   f"Направления и места: {info.get('directions')}\nМенеджер: {info.get('manager_name')} {info.get('manager_email')} {info.get('manager_phone')}\n"
        corpus.append({"slug": slug, "kind": "page", "text": page_txt, "meta": info})

        # 2) Учебный план — парсим названия дисциплин (required / electives)
        plan = parse_plan(info.get("plan_local_path"))
        if plan:
            req = "\n".join(plan.get("required", [])[:200])
            el = "\n".join(plan.get("electives", [])[:200])
            if req:
                corpus.append({"slug": slug, "kind": "plan_required", "text": req, "meta": {"bucket": "required"}})
            if el:
                corpus.append({"slug": slug, "kind": "plan_electives", "text": el, "meta": {"bucket": "electives"}})

    # Сохраним корпус на всякий случай
    Path(DATA_DIR).mkdir(parents=True, exist_ok=True)
    with open(CORPUS_PATH, "w", encoding="utf-8") as f:
        for item in corpus:
            f.write(json.dumps(item, ensure_ascii=False) + "\n")
    return corpus


def _normalize(v: np.ndarray) -> np.ndarray:
    n = np.linalg.norm(v, axis=1, keepdims=True) + 1e-9
    return v / n


def build_index(corpus: List[Dict[str, Any]]):
    texts = [c["text"] for c in corpus]
    X = embed_texts(texts)
    Xn = _normalize(X)
    meta = corpus
    np.savez(INDEX_PATH, Xn=Xn, meta=np.array(meta, dtype=object))


def load_index():
    if not os.path.exists(INDEX_PATH):
        return None, None
    data = np.load(INDEX_PATH, allow_pickle=True)
    return data["Xn"], data["meta"].tolist()


def search(query: str, top_k: int = 5) -> List[Tuple[float, Dict[str, Any]]]:
    Xn, meta = load_index()
    if Xn is None:
        return []
    q = _normalize(embed_texts([query]))[0]
    sims = (Xn @ q)
    idx = np.argsort(-sims)[:top_k]
    return [(float(sims[i]), meta[i]) for i in idx]
