from __future__ import annotations

import re
from pathlib import Path
from typing import Dict, List, Tuple

import pdfplumber

# Очень простой хелпер, чтобы вытащить блоки «Дисциплины по выбору» / «элективы»

ELECTIVE_KEYS = [
    "дисциплины по выбору",
    "блок дисциплин по выбору",
    "электив",
    "по выбору",
]

HEAD_KEYS = [
    "учебный план",
    "план подготовки",
    "curriculum",
]


def extract_text_pages(pdf_path: str) -> List[str]:
    pages = []
    with pdfplumber.open(pdf_path) as pdf:
        for page in pdf.pages:
            txt = page.extract_text() or ""
            pages.append(txt)
    return pages


def guess_courses_from_text(pages: List[str]) -> Dict[str, List[str]]:
    text = "\n".join(p for p in pages if p)
    lines = [re.sub(r"\s+", " ", ln.strip()) for ln in text.splitlines()]
    lines = [ln for ln in lines if ln]

    electives: List[str] = []
    required: List[str] = []

    # Грубая эвристика: собираем строки между «ключевыми» подзаголовками
    cur_bucket = None
    for ln in lines:
        low = ln.lower()
        if any(k in low for k in ELECTIVE_KEYS):
            cur_bucket = "electives"; continue
        if any(k in low for k in HEAD_KEYS):
            cur_bucket = None; continue
        if re.match(r"^[А-ЯA-Z0-9][^:]{3,}$", ln):
            # Похоже на название дисциплины (нет двоеточий, не коротко)
            if cur_bucket == "electives":
                electives.append(ln)
            else:
                required.append(ln)

    # Уникализируем и чистим шум
    def _clean(xs: List[str]) -> List[str]:
        seen, out = set(), []
        for x in xs:
            x2 = re.sub(r"\s+", " ", x).strip()
            if len(x2) < 5:
                continue
            if x2.lower().startswith("итоговые государственные"):
                continue
            if x2 not in seen:
                seen.add(x2); out.append(x2)
        return out[:200]

    return {"required": _clean(required), "electives": _clean(electives)}


def parse_plan(pdf_path: str) -> Dict[str, List[str]]:
    if not pdf_path or not Path(pdf_path).exists():
        return {"required": [], "electives": []}
    pages = extract_text_pages(pdf_path)
    return guess_courses_from_text(pages)
