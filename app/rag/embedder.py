from __future__ import annotations

from typing import List

import numpy as np
from openai import OpenAI

from app.config import EMBED_MODEL, OPENAI_API_KEY

_client = OpenAI(api_key=OPENAI_API_KEY)


def embed_texts(texts: List[str]) -> np.ndarray:
    # Ограничим длину, чтобы не падать
    texts = [t[:8000] for t in texts]
    resp = _client.embeddings.create(model=EMBED_MODEL, input=texts)
    vecs = [d.embedding for d in resp.data]
    return np.array(vecs, dtype=np.float32)


def embed_one(text: str) -> np.ndarray:
    return embed_texts([text])[0]
