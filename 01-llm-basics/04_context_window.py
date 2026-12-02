"""Контекст-окно: упираемся в стену и бинарным поиском находим реальный потолок.

Лимит модели и лимит сервера — разные вещи: qwen2.5 нативно держит 32K,
но Ollama по умолчанию выделяет 4096 токенов (ollama ps → CONTEXT,
в аргументах процесса видно -c 4096). Реальный потолок = min(модель, сервер).

Запуск из корня репо:
    .venv/bin/python 01-llm-basics/04_context_window.py

Если потолок ≈ 4096 — это дефолт Ollama, а не предел модели. Подними контекст
(в отдельном терминале) и перезапусти:
    OLLAMA_CONTEXT_LENGTH=16384 ollama serve
"""

import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from openai import BadRequestError  # noqa: E402

from common.llm import get_client, get_model  # noqa: E402

PHRASE = "Токены — единицы, в которых модель читает и пишет текст. "
PER_PHRASE = 10.0  # калибруется в main()


def prompt_tokens(client, model: str, text: str) -> int:
    r = client.chat.completions.create(
        model=model, messages=[{"role": "user", "content": text}], max_tokens=1
    )
    return r.usage.prompt_tokens


def fits(client, model: str, target_tokens: int) -> bool:
    """Влезает ли промпт на ~target_tokens в контекст? (400 от API — не влезает)"""
    reps = max(1, math.ceil(target_tokens / PER_PHRASE))
    try:
        client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": PHRASE * reps}],
            max_tokens=8,
        )
        return True
    except BadRequestError:
        return False


def main() -> None:
    client = get_client()
    model = get_model()

    # Калибровка: сколько токенов занимает одно вхождение фразы
    global PER_PHRASE
    baseline = prompt_tokens(client, model, "hi")
    long = prompt_tokens(client, model, PHRASE * 50)
    PER_PHRASE = (long - baseline) / 50

    print(f"model: {model}")
    print(f"калибровка: {PER_PHRASE:.1f} токенов/фразу, чат-шаблон ≈ {baseline} токенов\n")

    # Упираемся в стену напрямую: 32K токенов при дефолтном 4096
    print("=== прямой выстрел: 32K токенов при дефолтном контексте ===")
    try:
        client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": PHRASE * 3200}],
            max_tokens=8,
        )
        print("влезло (контекст у тебя поднят)\n")
    except BadRequestError as e:
        print(f"ошибка API: {str(e).splitlines()[0][:150]}\n")

    # Бинарный поиск: [low — влезает, high — не влезает]
    print("=== бинарный поиск реального потолка ===")
    low, high = 512, 65536
    if fits(client, model, high):
        low = high
    else:
        while high - low > 128:
            mid = (low + high) // 2
            ok = fits(client, model, mid)
            print(f"  пробуем {mid:>6} токенов → {'влезает' if ok else 'НЕ влезает'}")
            if ok:
                low = mid
            else:
                high = mid

    print(f"\nреальный потолок ≈ {low} токенов (модель {model} на твоём Ollama)")
    if low <= 4224:
        print("это дефолт Ollama (4096), а не предел модели: см. шапку файла, как поднять")


if __name__ == "__main__":
    main()
