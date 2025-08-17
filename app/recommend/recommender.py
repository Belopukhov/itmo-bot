from __future__ import annotations

import json
import re
from typing import Any, Dict, List

from app.config import META_PATH
from app.rag.index import search

REFUSALS = [
    "Извините, это вне тематики бота.",
    "Не могу подсказать по этому вопросу — я отвечаю только про две магистратуры.",
    "Кажется, вопрос не относится к программам ИТМО AI/AI Product.",
]

# Ключевые признаки для простого правила выбора программы
AI_KEYWORDS = [
    "ml", "machine learning", "машин", "алгоритм", "data engineer", "mlo", "research",
    "cv", "vision", "nlp", "llm", "генератив", "производительность", "backend", "python",
]
AIP_KEYWORDS = [
    "product", "продукт", "менедж", "метрики", "ab", "а/б", "ux", "ui", "go-to-market",
    "unit-эконом", "аналит", "sql", "bi", "маркет", "рост", "growth",
]


def score(bg: str, words: List[str]) -> int:
    bg_l = bg.lower()
    return sum(1 for w in words if w in bg_l)


def choose_program(bg: str) -> str:
    s_ai = score(bg, AI_KEYWORDS)
    s_aip = score(bg, AIP_KEYWORDS)
    if s_ai == s_aip:
        # Доп. сигнал от RAG: близость к описаниям
        best = search(bg, top_k=2)
        if best and any('ai_product' in b[1].get('slug','') for b in best[:1]):
            return 'ai_product'
        return 'ai'
    return 'ai' if s_ai > s_aip else 'ai_product'


def suggest_electives(program: str, bg: str) -> List[str]:
    # Берем топ-20 дисциплин из соответствующего bucket=electives, фильтруем по ключевым словам бэкграунда
    hits = search(f"{program} элективы {bg}", top_k=5)
    titles: List[str] = []
    for _, item in hits:
        if item.get('kind') == 'plan_electives':
            for line in item['text'].splitlines()[:50]:
                if len(line) > 5 and any(k in line.lower() for k in ['ml', 'данн', 'продукт', 'ux', 'nlp', 'vision', 'mlo', 'sql', 'рекамен', 'оцен', 'метрик','архит','devops','облач']):
                    titles.append(line.strip())
    # Уникализируем и ограничим 6 пунктами
    seen, out = set(), []
    for t in titles:
        t2 = re.sub(r"\s+", " ", t)
        if t2.lower() in seen:
            continue
        seen.add(t2.lower()); out.append(t2)
        if len(out) >= 6:
            break
    return out


def recommend(bg: str) -> Dict[str, Any]:
    program = choose_program(bg)
    electives = suggest_electives(program, bg)
    return {
        "program": program,
        "electives": electives,
    }
