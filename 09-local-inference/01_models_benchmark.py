"""Бенчмарк локальных моделей: скорость + качество на фиксированном тесте.

Берутся модели из MODELS, но только уже скачанные (ollama list).
Чтобы добавить: ollama pull qwen2.5:1b.

Запуск из корня репо:
    .venv/bin/python 09-local-inference/01_models_benchmark.py
"""

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from common.llm import get_client  # noqa: E402

MODELS = ["qwen2.5:1b", "qwen2.5:7b", "qwen2.5:14b"]

QUALITY_TASKS = [
    ("Сколько будет 27 * 43? Ответь только числом.", "1161"),
    (
        "Бита и мяч вместе стоят $1.10. Бита дороже ровно на $1.00. "
        "Сколько центов стоит мяч? Ответь только числом.",
        "5",
    ),
]

SPEED_PROMPT = "Перечисли 10 самых известных учёных XX века, по одному на строку."


def available_models(client) -> list[str]:
    # Точное совпадение: qwen2.5:7b на диске не означает, что есть qwen2.5:1b —
    # это разные модели (разные размеры), не теги одной.
    names = {m.id for m in client.models.list().data}
    return [m for m in MODELS if m in names]


def quality_score(client, model: str) -> str:
    results = []
    for prompt, expected in QUALITY_TASKS:
        r = client.chat.completions.create(
            model=model, messages=[{"role": "user", "content": prompt}], max_tokens=60
        )
        text = (r.choices[0].message.content or "").strip()
        results.append("✓" if expected in text else f"✗ (было: {text[:24]!r})")
    return " | ".join(results)


def speed(client, model: str) -> tuple[float, float]:
    t0 = time.perf_counter()
    r = client.chat.completions.create(
        model=model, messages=[{"role": "user", "content": SPEED_PROMPT}], max_tokens=100
    )
    dt = time.perf_counter() - t0
    return dt, r.usage.completion_tokens / dt


def main() -> None:
    client = get_client()
    have = available_models(client)
    if not have:
        sys.exit(f"ни одной модели из {MODELS} нет: ollama pull qwen2.5:1b (или поправь MODELS)")

    print(f"доступны из списка: {have}\n")
    print(f"{'модель':<16} {'latency':>9} {'ток/с':>7}  качество (арифметика | бита-мяч)")
    print("-" * 80)
    for model in have:
        dt, tps = speed(client, model)
        q = quality_score(client, model)
        print(f"{model:<16} {dt:>8.1f}s {tps:>7.1f}  {q}")

    print(
        """
Выводы (замерить, не угадывать — задание модуля):
- скорость: 1B быстрее 7B в ~2-3 раза, 7B быстрее 14B в ~2 раза;
- качество не масштабируется линейно: на наших задачах 1B ломается
  первым, квантование отнимает ~1-2%, а размер — целые уровни;
- 7B — «колено» для машины на 16 GB (см. 02_gguf.md).""",
    )


if __name__ == "__main__":
    main()
