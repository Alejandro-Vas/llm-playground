"""SSE-сервер: стримим токены LLM в браузер (03_sse_client.html).

Запуск (из корня репо):
    cd 04-streaming && ../.venv/bin/uvicorn sse_server:app --port 8000

Почему sse_server.py, а не 02_sse_server.py: uvicorn импортирует модуль
по имени, а имя модуля Python не может начинаться с цифры.
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi import FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse

from common.llm import get_client, get_model  # noqa: E402

app = FastAPI()

# Страницу открывают через file:// → origin "null", CORS обязателен
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["GET"],
)


@app.get("/stream")
def stream(prompt: str = Query(..., min_length=1), max_tokens: int = Query(200, le=1000)) -> StreamingResponse:
    client = get_client()
    model = get_model()

    def generate():
        stream = client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": prompt}],
            stream=True,
            max_tokens=max_tokens,
        )
        for chunk in stream:
            if not chunk.choices:
                continue
            delta = chunk.choices[0].delta.content
            if delta:
                yield f"data: {json.dumps({'token': delta}, ensure_ascii=False)}\n\n"
        yield "data: {\"done\": true}\n\n"

    return StreamingResponse(generate(), media_type="text/event-stream")
