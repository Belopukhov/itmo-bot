from __future__ import annotations

import random

from app.rag.retriever import is_on_topic
from app.recommend.recommender import REFUSALS


def gatekeep(question: str) -> bool:
    return is_on_topic(question, threshold=0.12)


def off_topic_reply() -> str:
    return random.choice(REFUSALS)
