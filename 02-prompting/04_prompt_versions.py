"""Версионирование промптов: промпт — код, его меняют, тестируют, откатывают.

Одна задача (вытащить название фильма из отзыва), три версии промпта.

Запуск из корня репо:
    .venv/bin/python 02-prompting/04_prompt_versions.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from common.llm import get_client, get_model  # noqa: E402

VERSIONS = {
    "v1": "Извлеки название фильма из текста",
    "v2": (
        "Извлеки название фильма из текста. Ответь только названием — "
        "без кавычек, без слов «фильм», без пояснений."
    ),
    "v3": (
        "Извлеки название фильма из текста. Ответь только названием — "
        "без кавычек, без слов «фильм», без пояснений. "
        "Если конкретный фильм не упомянут, ответь: нет фильма\n"
        "Примеры:\n"
        "Текст: Я вчера посмотрел Дюну и был поражён.\n"
        "Ответ: Дюна\n"
        "Текст: Мы сходили в кинотеатр, но там сломался проектор и вернули деньги.\n"
        "Ответ: нет фильма"
    ),
}

TESTS = [
    "Я вчера посмотрел Дюну и был поражён. Финал странный.",
    "Концерт был отличный, но билеты переоценены.",  # фильма нет
    "После «Оппенгеймера» два дня не мог уснуть.",
]


def run(client, model: str, prompt: str, text: str) -> str:
    r = client.chat.completions.create(
        model=model,
        messages=[{"role": "user", "content": f"{prompt}\n\nТекст: {text}"}],
        max_tokens=30,
    )
    return (r.choices[0].message.content or "").strip().splitlines()[0] if r.choices[0].message.content else ""


def main() -> None:
    client = get_client()
    model = get_model()

    print(f"model: {model}\n")
    header = "тест".ljust(58) + " | ".join(f"{v:<12}" for v in VERSIONS)
    print(header)
    print("-" * 100)
    for text in TESTS:
        row = text[:54].ljust(58)
        for prompt in VERSIONS.values():
            row += " | " + run(client, model, prompt, text)[:12].ljust(12)
        print(row)

    print(
        """
Вывод: v1 — «код без тестов» (вывод любой), v2 — договор о формате,
v3 — примеры + краевой случай. В проде промпты живут в реестре с
версиями и тест-сьютом — см. 10-evaluation (03_prompt_regression.py).""",
    )


if __name__ == "__main__":
    main()
