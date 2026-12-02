"""Роли: system vs user — почему инструкция лучше живёт в system.

Запуск из корня репо:
    .venv/bin/python 02-prompting/01_system_vs_user.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from common.llm import get_client, get_model  # noqa: E402

TASK_1 = "Прореви код: def f(): return 1 + 1"
TASK_2 = "И что мне делать вместо этого?"
REVIEWER = (
    "Ты — язвительный код-ревьюер. Отвечай 1-2 предложениями, "
    "конкретно, без перехода на личности."
)


def chat(client, model: str, messages: list[dict]) -> str:
    r = client.chat.completions.create(model=model, messages=messages, max_tokens=150)
    return r.choices[0].message.content or ""


def main() -> None:
    client = get_client()
    model = get_model()

    # A: инструкция в system — персона держится, история растёт
    a = chat(
        client,
        model,
        [
            {"role": "system", "content": REVIEWER},
            {"role": "user", "content": TASK_1},
            {"role": "assistant", "content": "Однострочное ревью."},
            {"role": "user", "content": TASK_2},
        ],
    )

    # B: инструкция в первом user — с ростом истории «размывается»
    b = chat(
        client,
        model,
        [
            {"role": "user", "content": f"Действуй как {REVIEWER}\n\n{TASK_1}"},
            {"role": "assistant", "content": "Однострочное ревью."},
            {"role": "user", "content": TASK_2},
        ],
    )

    print(f"model: {model}\n")
    print("=== A: инструкция в system ===\n")
    print(a)
    print("\n=== B: инструкция в user ===\n")
    print(b)
    print(
        """
Вывод: system — «рамка» разговора, она не конкурирует с историей.
Инструкция внутри user — просто одно из сообщений: чем дальше ход,
тем сильнее модель «забывает» её. На коротких задачах разница мелкая,
на длинной истории — ощутимая.""",
    )


if __name__ == "__main__":
    main()
