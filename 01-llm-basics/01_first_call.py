"""Анатомия ответа: что API возвращает, кроме текста.

Запуск из корня репо:
    .venv/bin/python 01-llm-basics/01_first_call.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from common.llm import get_client, get_model  # noqa: E402


def main() -> None:
    client = get_client()

    response = client.chat.completions.create(
        model=get_model(),
        messages=[
            {"role": "user", "content": "Перескажи одним абзацем, что такое токен и чем он отличается от слова."},
        ],
    )

    choice = response.choices[0]
    usage = response.usage

    print("=== текст ответа ===")
    print(choice.message.content)
    print()
    print("=== что ещё пришло (бухгалтерия) ===")
    print(f"model:             {response.model}")
    print(f"finish_reason:     {choice.finish_reason}   # stop | length | tool_calls")
    print(f"prompt_tokens:     {usage.prompt_tokens}   # сколько прислали мы")
    print(f"completion_tokens: {usage.completion_tokens}  # сколько сгенерировала модель")
    print(f"total_tokens:      {usage.total_tokens}")


if __name__ == "__main__":
    main()
