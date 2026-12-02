"""RAG-сервер для экспериментов в браузере (rag_client.html).

Запуск (из корня репо):
    cd 06-rag && ../.venv/bin/uvicorn rag_server:app --port 8010

Порт 8010: 8000 занят модулем 04. Индекс берётся из кэша
(data/vector_store.faiss), а если его нет — соберётся при первом запросе.
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi import FastAPI, Query  # noqa: E402
from fastapi.middleware.cors import CORSMiddleware  # noqa: E402
from fastapi.responses import StreamingResponse  # noqa: E402

from rag.generator import generate_stream  # noqa: E402
from rag.pipeline import build, docs_fingerprint  # noqa: E402
from rag.retriever import Retriever  # noqa: E402

app = FastAPI()

# Страницу открывают через file:// → origin "null", CORS обязателен
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["GET", "POST"],
)

_retriever: Retriever | None = None
_fingerprint: tuple | None = None


def get_retriever() -> Retriever:
    """Ленивая инициализация + автопересборка при изменении корпуса."""
    global _retriever, _fingerprint
    fp = docs_fingerprint()
    if _retriever is None or fp != _fingerprint:
        store = build()
        _retriever = Retriever(store, store.texts)
        _fingerprint = fp
    return _retriever


@app.get("/health")
def health():
    """Лёгкая проверка: сервер жив, индекс собран/загружен."""
    if _retriever is None:
        return {"ok": True, "index": "не загружен (соберётся при первом вопросе)"}
    return {
        "ok": True,
        "chunks": len(_retriever.chunks),
        "sources": sorted({m.get("source", "?") for m in _retriever.store.metas}),
        "stale": docs_fingerprint() != _fingerprint,
    }


@app.post("/rebuild")
def rebuild():
    """Пересобрать индекс (полезно при A/B чанкования)."""
    global _retriever, _fingerprint
    store = build(force=True)
    _retriever = Retriever(store, store.texts)
    _fingerprint = docs_fingerprint()
    return {"ok": True, "chunks": len(store.texts)}


@app.get("/ask")
def ask(
    query: str = Query(..., min_length=1),
    top_k: int = Query(3, ge=1, le=20),
    hybrid: bool = Query(False),
) -> StreamingResponse:
    retriever = get_retriever()
    contexts = retriever.retrieve(query, top_k=top_k, hybrid=hybrid)

    def events():
        # первый кадр — найденные чанки, чтобы UI показал их сразу
        found = {
            "retrieved": [
                {"score": c["score"], "source": c["source"], "text": c["text"]}
                for c in contexts
            ]
        }
        yield f"data: {json.dumps(found, ensure_ascii=False)}\n\n"
        for token in generate_stream(query, contexts):
            yield f"data: {json.dumps({'token': token}, ensure_ascii=False)}\n\n"
        yield 'data: {"done": true}\n\n'

    return StreamingResponse(events(), media_type="text/event-stream")
