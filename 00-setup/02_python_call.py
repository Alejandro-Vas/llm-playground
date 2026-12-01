"""Первый запрос через openai-SDK с использованием фабрики common/llm.py.

Запуск из корня репо:
    .venv/bin/python 00-setup/02_python_call.py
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
            {"role": "user", "content": "Ответь одним предложением: кто ты и какая ты модель?"}
        ],
    )

    print(response.choices[0].message.content)
    usage = response.usage
    if usage:
        print(f"tokens: prompt={usage.prompt_tokens}, completion={usage.completion_tokens}")


if __name__ == "__main__":
    main()
