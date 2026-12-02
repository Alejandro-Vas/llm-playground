"""Chain-of-thought: почему «рассуждай по шагам» меняет ответ.

Задача «бита и мяч»: интуитивный ответ (10 центов) неверен,
правильный — 5 центов. Без CoT модель 7B чаще «ведётся».

Запуск из корня репо:
    .venv/bin/python 02-prompting/03_cot.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from common.llm import get_client, get_model  # noqa: E402

RUNS = 3
PUZZLE = (
    "Бита и мяч вместе стоят $1.10. Бита дороже мяча ровно на $1.00. "
    "Сколько стоит мяч?"
)


def solve(client, model: str, prompt: str) -> str:
    r = client.chat.completions.create(
        model=model,
        messages=[{"role": "user", "content": prompt}],
        max_tokens=300,
    )
    return r.choices[0].message.content or ""


def is_correct(text: str) -> bool:
    t = text.lower()
    return "0.05" in t or "5 cents" in t or "5 цент" in t or "5¢" in t


def main() -> None:
    client = get_client()
    model = get_model()

    direct = f"{PUZZLE}\n\nОтветь только суммой."
    cot = (
        f"{PUZZLE}\n\nРешай по шагам: обозначь цену мяча как x, составь уравнение, "
        "реши. В конце напиши 'Ответ: ...'"
    )

    print(f"model: {model}\n")
    for name, prompt in [("прямой", direct), ("CoT (по шагам)", cot)]:
        correct = 0
        print(f"=== {name} ===")
        for i in range(RUNS):
            text = solve(client, model, prompt)
            ok = is_correct(text)
            correct += ok
            first_line = text.strip().splitlines()[0][:80]
            print(f"  запуск {i + 1}: {'✓' if ok else '✗'} {first_line}")
        print(f"  → верно: {correct}/{RUNS}\n")

    print(
        """Вывод: CoT «раскладывает черновик» — каждый промежуточный шаг
проверяет следующий. Для моделей 7-8B это самый дешёвый способ поднять
точность на логике. Цена: шаги — это токены (модуль 01).""",
    )


if __name__ == "__main__":
    main()
