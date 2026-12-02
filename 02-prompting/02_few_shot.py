"""Few-shot: 0 / 2 / 4 примера — стабильность классификации.

Один и тот же тикет классифицируем RUNS раз для каждого варианта и
сравниваем долю совпадения ответов, а не один «случайно удачный» ответ.

Запуск из корня репо:
    .venv/bin/python 02-prompting/02_few_shot.py
(~10 запусков × 3 варианта × 4 тикета ≈ 1-2 мин локально)
"""

import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from common.llm import get_client, get_model  # noqa: E402

RUNS = 10

SYSTEM = "Классифицируй тикет. Ответь ровно одним словом: billing, bug или question."

EXAMPLES = [
    ("Мне дважды списались деньги за подписку", "billing"),
    ("Кнопка профиля не работает", "bug"),
    ("Как сменить пароль?", "question"),
    ("Оплата прошла, но чек не пришёл", "billing"),
]

TICKETS = [
    "Сайт не грузится, все получают 502",
    "Есть ли семейный тариф?",
    ("Списали деньги, хотя я отменил подписку накануне"),
    ("Как выгрузить свои данные?"),
]


def classify(client, model: str, ticket: str, n_examples: int) -> str:
    messages = [{"role": "system", "content": SYSTEM}]
    for text, label in EXAMPLES[:n_examples]:
        messages.append({"role": "user", "content": text})
        messages.append({"role": "assistant", "content": label})
    messages.append({"role": "user", "content": ticket})
    r = client.chat.completions.create(model=model, messages=messages, max_tokens=4)
    text = (r.choices[0].message.content or "").strip().lower()
    return text.split()[0] if text else ""


def main() -> None:
    client = get_client()
    model = get_model()

    for n_examples, label in [(0, "zero-shot"), (2, "2-shot"), (4, "4-shot")]:
        print(f"=== {label} ({n_examples} примеров) ===")
        for ticket in TICKETS:
            answers = Counter(classify(client, model, ticket, n_examples) for _ in range(RUNS))
            top, count = answers.most_common(1)[0]
            dist = ", ".join(f"{k}×{v}" for k, v in answers.most_common())
            print(f"  {ticket[:46]:<48} → {top:<10} (стабильность {count * 100 // RUNS:>3}% | {dist})")
        print()

    print(
        """Вывод: примеры стабилизируют вывод. В проде число примеров выбирают
по измеренной стабильности (и цене токенов), а не по ощущению.""",
    )


if __name__ == "__main__":
    main()
