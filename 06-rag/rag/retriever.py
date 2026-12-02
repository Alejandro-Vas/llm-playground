"""Ретривер: вектора + (опционально) BM25-lite — hybrid search.

Зачем hybrid: чистые вектора теряют точные термины
(запрос «FAISS IndexFlatIP» семантически ближе к «векторное
хранилище», а не к чанку, где термин написан буквально).
BM25 добирает по словам. A/B: demo.py --hybrid.
"""

import math
import re
from collections import Counter

import numpy as np

from rag.vector_store import VectorStore

TOKEN_RE = re.compile(r"[\w-]+", re.UNICODE)


def tokenize(text: str) -> list[str]:
    return TOKEN_RE.findall(text.lower())


def bm25_scores(query: str, docs: list[str], k1: float = 1.5, b: float = 0.75) -> np.ndarray:
    """BM25-lite в ~15 строк: TF-IDF с нормировкой длины документа."""
    doc_tokens = [tokenize(d) for d in docs]
    n = max(len(docs), 1)
    avg_len = sum(len(t) for t in doc_tokens) / n
    df: Counter[str] = Counter(tok for t in doc_tokens for tok in set(t))

    scores = np.zeros(n, dtype="float32")
    q_tokens = tokenize(query)
    for i, t in enumerate(doc_tokens):
        tf = Counter(t)
        for q in q_tokens:
            if q not in df:
                continue
            idf = math.log(1 + (n - df[q] + 0.5) / (df[q] + 0.5))
            f = tf.get(q, 0)
            scores[i] += idf * f * (k1 + 1) / (f + k1 * (1 - b + b * len(t) / avg_len))
    return scores


def normalize(x: np.ndarray) -> np.ndarray:
    lo, hi = float(x.min()), float(x.max())
    if hi - lo < 1e-9:
        return np.zeros_like(x)
    return (x - lo) / (hi - lo)


class Retriever:
    def __init__(self, store: VectorStore, chunks: list[str]) -> None:
        self.store = store
        self.chunks = chunks

    def retrieve(self, query: str, top_k: int = 3, hybrid: bool = False) -> list[dict]:
        """Запрос → top-k чанков со score и источником."""
        # FAISS отдаёт (score, index) в порядке убывания score — раскладываем
        # по исходным индексам чанков, иначе argsort ниже сортирует позиции выдачи
        vec = np.zeros(len(self.chunks), dtype="float32")
        for score, idx in self.store.search(query, len(self.chunks)):
            vec[idx] = score
        if not hybrid:
            scores = vec
        else:
            bm25 = bm25_scores(query, self.chunks)
            scores = 0.5 * normalize(vec) + 0.5 * normalize(bm25)
        ranked = np.argsort(-scores)[:top_k]
        return [
            {
                "text": self.chunks[i],
                "score": round(float(scores[i]), 4),
                "source": self.store.metas[i].get("source", "?"),
            }
            for i in ranked
        ]
