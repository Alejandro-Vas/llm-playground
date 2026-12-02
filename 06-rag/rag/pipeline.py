"""Пайплайн: docs → чанки → эмбеддинги → FAISS (кэш) → retrieve → generate.

Сборка индекса (один раз, дальше кэш):
    .venv/bin/python 06-rag/pipeline.py
    .venv/bin/python 06-rag/pipeline.py --force   # пересобрать
"""

import sys
from pathlib import Path

MODULE_DIR = Path(__file__).resolve().parent.parent  # 06-rag

sys.path.insert(0, str(MODULE_DIR))  # rag
sys.path.insert(0, str(MODULE_DIR.parent))  # корень репо: common

from rag import chunking  # noqa: E402
from rag.vector_store import VectorStore  # noqa: E402

DOCS_DIR = MODULE_DIR / "data" / "docs"
STORE_PATH = str(MODULE_DIR / "data" / "vector_store.faiss")


def read_docs() -> list[tuple[str, str]]:
    """[(text, source), ...] из data/docs/**/*.md (рекурсивно, подпапки — часть source)."""
    return [
        (f.read_text(encoding="utf-8"), f.relative_to(DOCS_DIR).as_posix())
        for f in sorted(DOCS_DIR.rglob("*.md"))
    ]


def docs_fingerprint() -> tuple[int, float]:
    """(файлов, самый свежий mtime) — меняется при любой правке корпуса."""
    files = list(DOCS_DIR.rglob("*.md"))
    return (len(files), max((f.stat().st_mtime for f in files), default=0.0))


def index_is_stale() -> bool:
    """Индекс старше корпуса (или его нет) — пора пересобирать."""
    if not Path(STORE_PATH).exists():
        return True
    built_at = Path(STORE_PATH).stat().st_mtime
    return any(f.stat().st_mtime > built_at for f in DOCS_DIR.rglob("*.md"))


def build(force: bool = False) -> VectorStore:
    if not force and not index_is_stale():
        store = VectorStore(STORE_PATH)
        store.load()
        print(f"индекс уже есть: {STORE_PATH} ({len(store.texts)} чанков; --force для пересборки)")
        return store
    if Path(STORE_PATH).exists():
        print("корпус изменился — пересобираю индекс")

    chunks: list[str] = []
    metas: list[dict] = []
    for text, source in read_docs():
        # Заголовок файла ("# Toyota: ...") в каждом чанке: эмбеддинг видит марку,
        # иначе «какое масло лить» уводит в чужой файл с тем же словом
        title = next((ln for ln in text.splitlines() if ln.startswith("# ")), "")
        # Задание модуля: заменить на chunking.chunk_by_headings(text)
        # и сравнить качество ответов на тех же вопросах
        for chunk in chunking.chunk_text(text, max_chars=500, overlap=100):
            chunks.append(f"{title}\n{chunk}" if title else chunk)
            metas.append({"source": source})

    store = VectorStore(STORE_PATH)
    store.add(chunks, metas)
    store.save()
    print(f"индекс собран: {len(chunks)} чанков из {len({m['source'] for m in metas})} файлов → {STORE_PATH}")
    return store


if __name__ == "__main__":
    build(force="--force" in sys.argv)
