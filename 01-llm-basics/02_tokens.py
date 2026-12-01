"""Что такое токен: меряем «извне», без токенизатора.

Токенизатор модели нам недоступен, поэтому единственный надёжный источник
количества токенов — поле usage в ответе API. Схема: прислали текст,
прочитали prompt_tokens.

Запуск из корня репо:
    .venv/bin/python 01-llm-basics/02_tokens.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from common.llm import get_client, get_model  # noqa: E402


def count_tokens(client, model: str, text: str) -> int:
    """prompt_tokens для текста в минимальной chat-рамке (completion ≈ 1 токен)."""
    response = client.chat.completions.create(
        model=model,
        messages=[{"role": "user", "content": text}],
        max_tokens=1,
    )
    return response.usage.prompt_tokens


def main() -> None:
    client = get_client()
    model = get_model()

    print(f"model: {model}\n")
    print(f"{'язык':<10} {'символ':>6} {'слов':>5} {'токенов':>8}  текст")
    print("-" * 84)

    examples = [
        ("English", "The quick brown fox jumps over the lazy dog. Hello, how are you today?"),
        ("Русский", "Быстрая коричневая лиса перепрыгивает ленивую собаку. Привет, как дела?"),
        ("Код", "const result = items.filter((item) => item.isActive).map((item) => item.id);"),
    ]
    for name, text in examples:
        tokens = count_tokens(client, model, text)
        words = len(text.split())
        print(f"{name:<10} {len(text):>6} {words:>5} {tokens:>8}  {text[:48]}...")

    baseline = count_tokens(client, model, "hi")
    print()
    print(f"'hi' = {baseline} токенов: это чат-шаблон (system-рамка) + само слово.")
    print("→ На те же самые 13 слов по-русски уходит заметно больше токенов, чем по-английски.")

    print("\n=== max_tokens: обрыв ответа посреди токена ===")
    for limit in (10, 40):
        response = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "user", "content": "Составь список названий фруктов на английском, по одному на строку, без нумерации."},
            ],
            max_tokens=limit,
        )
        choice = response.choices[0]
        print(f"max_tokens={limit:<4} finish_reason={choice.finish_reason:<6} "
              f"completion_tokens={response.usage.completion_tokens}")
        print(f"  → {choice.message.content!r}")
        print()


if __name__ == "__main__":
    main()
