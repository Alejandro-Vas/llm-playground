"""Стриминг на Python: токены по одному, TTFT, остановка генерации.

Запуск из корня репо:
    .venv/bin/python 04-streaming/01_stream_print.py
"""

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from common.llm import get_client, get_model  # noqa: E402


def stream_once(client, model: str, prompt: str, stop_after: int | None = None) -> None:
    start = time.perf_counter()
    first: float | None = None
    chunks = 0
    print(prompt[:50] + "…")
    stream = client.chat.completions.create(
        model=model,
        messages=[{"role": "user", "content": prompt}],
        stream=True,
        max_tokens=1000,
    )
    for chunk in stream:
        if not chunk.choices:
            continue
        delta = chunk.choices[0].delta.content
        if delta:
            chunks += 1
            if first is None:
                first = time.perf_counter() - start
                print(f"  [TTFT: {first:.2f}s]", end=" ")
            sys.stdout.write(delta)
            sys.stdout.flush()
            if stop_after and chunks >= stop_after:
                print(
                    f"\n  [клиент перестал слушать после {chunks} чанков — "
                    "для нас генерация 'отменена']"
                )
                stream.close()
                return
    total = time.perf_counter() - start
    print(f"\n  [итог: {total:.2f}s, {chunks} чанков]\n")


def main() -> None:
    client = get_client()
    model = get_model()
    prompt = "Перечисли плюсы стриминга в веб-приложениях. Короткий список."

    print(f"model: {model}\n")
    print("=== полный стрим ===")
    stream_once(client, model, prompt)

    print("=== прерванный стрим (стоп после 15 чанков) ===")
    stream_once(client, model, prompt, stop_after=15)

    print(
        """Вывод:
- TTFT (time to first token) — то, что чувствует пользователь;
- остановка = закрыть стрим на клиенте; сервер может догенерировать
  в фоне — соединение уже не важно.""",
    )


if __name__ == "__main__":
    main()
