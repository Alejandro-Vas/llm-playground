"""Минимальный векторный хранилище на FAISS + кэш на диске."""

import json

import faiss
import numpy as np

from rag.embeddings import embed


class VectorStore:
    """IndexFlatIP: inner product; векторы нормализованы → косинус."""

    def __init__(self, path: str) -> None:
        self.path = path  # .../data/vector_store.faiss
        self.index: faiss.Index | None = None
        self.metas: list[dict] = []
        self.texts: list[str] = []

    def add(self, texts: list[str], metas: list[dict]) -> None:
        vecs = embed(texts)
        self.index = faiss.IndexFlatIP(vecs.shape[1])
        self.index.add(vecs)
        self.texts = texts
        self.metas = metas

    def save(self) -> None:
        faiss.write_index(self.index, self.path)
        with open(self.path + ".metas.json", "w", encoding="utf-8") as f:
            json.dump(self.metas, f, ensure_ascii=False)
        with open(self.path + ".texts.json", "w", encoding="utf-8") as f:
            json.dump(self.texts, f, ensure_ascii=False)

    def load(self) -> None:
        self.index = faiss.read_index(self.path)
        with open(self.path + ".metas.json", encoding="utf-8") as f:
            self.metas = json.load(f)
        with open(self.path + ".texts.json", encoding="utf-8") as f:
            self.texts = json.load(f)

    def search(self, query: str, k: int) -> list[tuple[float, int]]:
        """Запрос → top-k по косинусу: [(score, index), ...]"""
        q = embed([query])[0]
        scores, idxs = self.index.search(q.reshape(1, -1), k)
        return [(float(s), int(i)) for s, i in zip(scores[0], idxs[0])]
