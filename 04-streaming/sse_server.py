"""SSE-сервер: стримим токены LLM в браузер (03_sse_client.html).

Запуск (из корня репо):
    cd 04-streaming && ../.venv/bin/uvicorn sse_server:app --port 8000

Почему sse_server.py, а не 02_sse_server.py: uvicorn импортирует модуль
по имени, а имя модуля Python не может начинаться с цифры.
"""

import json
import os
import subprocess
import sys
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi import FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse

from common.llm import get_client, get_model  # noqa: E402

app = FastAPI()

# Страницу открывают через file:// → origin "null", CORS обязателен
# POST — для кнопки «перезапуск» (preflight-запрос проверяет allow_methods)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["GET", "POST"],
)

PORT = 8000  # тот же, что в README и в клиентской странице


@app.get("/health")
def health():
    """Лёгкая проверка без LLM: сервер жив и Ollama достижима."""
    try:
        get_client().models.list()
        ollama = "ok"
    except Exception:
        ollama = "недоступна"
    return {"ok": True, "ollama": ollama}


def _respawn() -> None:
    """Отдельный «помощник»: ждёт, пока старый освободит порт, запускает новый uvicorn.

    Помощник обязателен: таймер-тред в старом процессе умирает вместе с ним
    (os._exit), а новый процесс не сможет занять порт, пока старый жив.
    """
    helper = (
        "import socket, subprocess, sys, time\n"
        f"port = {PORT}\n"
        f"log = open({str(Path(__file__).parent / 'server.log')!r}, 'ab')\n"
        "for _ in range(50):  # до 10с ждём освобождения порта\n"
        "    s = socket.socket()\n"
        "    try:\n"
        "        s.bind(('127.0.0.1', port)); s.close(); break\n"
        "    except OSError:\n"
        "        time.sleep(0.2)\n"
        "else:\n"
        "    sys.exit('порт не освободился')\n"
        "subprocess.Popen(\n"
        f"    [sys.executable, '-m', 'uvicorn', 'sse_server:app', '--port', str(port), '--host', '127.0.0.1'],\n"
        f"    cwd={str(Path(__file__).parent)!r}, stdout=log, stderr=subprocess.STDOUT,\n"
        ")\n"
    )
    subprocess.Popen([sys.executable, "-c", helper], start_new_session=True)


@app.post("/restart")
def restart():
    """Самозапуск для кнопки на странице: отвечаем → запускаем помощника →
    через 0.5с умираем (отдаём порт) → помощник рождает новый процесс."""
    _respawn()
    threading.Timer(0.5, os._exit, args=[0]).start()
    return {"restarting": True}


@app.get("/stream")
def stream(
    prompt: str = Query(..., min_length=1),
    max_tokens: int = Query(2000, ge=1, le=4000),  # дефолт 2000 (для длинных списков); потолок — контекст модели (≈4096)
    temperature: float = Query(0.7, ge=0, le=2),
) -> StreamingResponse:
    client = get_client()
    model = get_model()

    def generate():
        stream = client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": prompt}],
            stream=True,
            max_tokens=max_tokens,
            temperature=temperature,
            stream_options={"include_usage": True},  # usage — только в финальном чанке
        )
        usage = None
        for chunk in stream:
            if chunk.usage:  # финальный чанк: бухгалтерия, без content
                usage = chunk.usage
                continue
            if not chunk.choices:
                continue
            delta = chunk.choices[0].delta.content
            if delta:
                yield f"data: {json.dumps({'token': delta}, ensure_ascii=False)}\n\n"
        payload = {"done": True}
        if usage:  # провайдер не вернул usage — финальный кадр без него
            payload["usage"] = {
                "prompt_tokens": usage.prompt_tokens,
                "completion_tokens": usage.completion_tokens,
                "total_tokens": usage.total_tokens,
            }
        yield f"data: {json.dumps(payload)}\n\n"

    return StreamingResponse(generate(), media_type="text/event-stream")
