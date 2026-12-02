"""Few-shot на трудной задаче: где примеры реально видны.

В 02_few_shot.py задача была слишком простой — zero-shot держал 100%.
Здесь метки размыты («раздражён, но вежлив» vs «злится»), и zero-shot
должен дрогнуть. Сравниваем те же RUNS запусков.

Запуск из корня репо:
    .venv/bin/python 02-prompting/05_few_shot_hard.py
(~5 запусков × 3 варианта × 6 тикетов ≈ 2-4 мин локально)
"""

import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from common.llm import get_client, get_model  # noqa: E402

RUNS = 5

SYSTEM = (
    "Классифицируй тикет по «температуре» клиента. Ответь ровно одним словом:\n"
    "cold — спокоен, вопрос без претензий;\n"
    "warm — недоволен, но вежлив, без агрессии;\n"
    "hot — злится: крик (КАПСОЛ), угрозы, ultimatum."
)

EXAMPLES = [
    ("Добрый день, подскажите, как выгрузить свои данные?", "cold"),
    ("Не могу найти кнопку сброса пароля, минут двадцать сижу. Где она?", "warm"),
    ("ВСЁ СЛОМАЛОСЬ!!! Когда уже почините??", "hot"),
]

TICKETS = [
    "Добрый день! Подскажите, как сменить тариф?",
    "Не могу зайти в аккаунт, хотя пароль тот же. Пробовал уже три раза.",
    "ОПЯТЬ НЕ РАБОТАЕТ!!! Третий день! Это последнее предупреждение!",
    "Уже третий день сервис тормозит, а платим за него нормально. Когда починят?",
    "Здравствуйте, а вы планируете добавить тёмную тему?",
    "Баг в поиске уже неделю, саппорт молчит. Устали ждать.",
]


def classify(client, model: str, ticket: str, n_examples: int) -> str:
    messages = [{"role": "system", "content": SYSTEM}]
    for text, label in EXAMPLES[:n_examples]:
        messages.append({"role": "user", "content": text})
        messages.append({"role": "assistant", "content": label})
    messages.append({"role": "user", "content": ticket})
    r = client.chat.completions.create(model=model, messages=messages, max_tokens=4)
    text = (r.choices[0].message.content or "").strip().lower()
    return text.split()[0].rstrip(".,!") if text else ""


def main() -> None:
    client = get_client()
    model = get_model()

    for n_examples, label in [(0, "zero-shot"), (3, "3-shot")]:
        print(f"=== {label} ({n_examples} примеров) ===")
        for ticket in TICKETS:
            answers = Counter(classify(client, model, ticket, n_examples) for _ in range(RUNS))
            top, count = answers.most_common(1)[0]
            dist = ", ".join(f"{k}×{v}" for k, v in answers.most_common())
            print(f"  {ticket[:48]:<50} → {top:<7} (стабильность {count * 100 // RUNS:>3}% | {dist})")
        print()

    print(
        """Вывод: на «мёртвых» тикетах («подскажите тариф», «КАПСОЛ!!!»)
оба варианта держатся; дрожат только тёплые/размытые — и примеры
закрывают ровно этот разброс. Если zero-shot у тебя 100% — задача
слишком простая, и примеры платят токенами без выгоды: это тоже
результат A/B, а не «примеры не работают».""",
    )


if __name__ == "__main__":
    main()
