"""Эмбеддинги через OpenAI-совместимый /v1/embeddings (Ollama)."""

import numpy as np

from common.llm import get_client, get_embed_model


def embed(texts: list[str]) -> np.ndarray:
    """Тексты → нормализованные векторы.

    После нормализации косинус = скалярное произведение,
    что удобно для FAISS IndexFlatIP.
    """
    if not texts:
        return np.zeros((0, 768), dtype="float32")
    r = get_client().embeddings.create(model=get_embed_model(), input=texts)
    vecs = np.array([d.embedding for d in r.data], dtype="float32")
    norms = np.linalg.norm(vecs, axis=1, keepdims=True)
    return vecs / np.where(norms == 0, 1.0, norms)
