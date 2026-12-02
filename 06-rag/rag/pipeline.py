"""Пайплайн: docs → чанки → эмбеддинги → FAISS (кэш) → retrieve → generate.

Сборка индекса (один раз, дальше кэш):
    .venv/bin/python 06-rag/pipeline.py
    .venv/bin/python 06-rag/pipeline.py --force   # пересобрать
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from rag import chunking  # noqa: E402
from rag.vector_store import VectorStore  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parent.parent
DOCS_DIR = REPO_ROOT / "06-rag" / "data" / "docs"
STORE_PATH = str(REPO_ROOT / "06-rag" / "data" / "vector_store.faiss")


def read_docs() -> list[tuple[str, str]]:
    """[(text, source), ...] из data/docs/*.md"""
    return [(f.read_text(encoding="utf-8"), f.name) for f in sorted(DOCS_DIR.glob("*.md"))]


def build(force: bool = False) -> VectorStore:
    if not force and Path(STORE_PATH).exists():
        store = VectorStore(STORE_PATH)
        store.load()
        print(f"индекс уже есть: {STORE_PATH} ({len(store.texts)} чанков; --force для пересборки)")
        return store

    chunks: list[str] = []
    metas: list[dict] = []
    for text, source in read_docs():
        # Задание модуля: заменить на chunking.chunk_by_headings(text)
        # и сравнить качество ответов на тех же вопросах
        for chunk in chunking.chunk_text(text, max_chars=500, overlap=100):
            chunks.append(chunk)
            metas.append({"source": source})

    store = VectorStore(STORE_PATH)
    store.add(chunks, metas)
    store.save()
    print(f"индекс собран: {len(chunks)} чанков из {len({m['source'] for m in metas})} файлов → {STORE_PATH}")
    return store


if __name__ == "__main__":
    build(force="--force" in sys.argv)
