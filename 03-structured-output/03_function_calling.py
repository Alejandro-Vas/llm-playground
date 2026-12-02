"""Function calling: модель формит вызов — выполняем мы.

Запуск из корня репо:
    .venv/bin/python 03-structured-output/03_function_calling.py
"""

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from common.llm import get_client, get_model  # noqa: E402

# --- инструменты: модель видит только схему, код не видит ---

WEATHER = {
    "berlin": "18°C, облачно",
    "tokyo": "24°C, солнечно",
    "moscow": "3°C, снег",
}

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "get_weather",
            "description": "Погода в городе (city — имя города, строчные латиницей)",
            "parameters": {
                "type": "object",
                "properties": {"city": {"type": "string"}},
                "required": ["city"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "calculate",
            "description": "Посчитать арифметическое выражение: + - * / и скобки",
            "parameters": {
                "type": "object",
                "properties": {"expression": {"type": "string"}},
                "required": ["expression"],
            },
        },
    },
]


# --- выполнение: код наш, модель только предлагает ---

def run_tool(name: str, args: dict) -> str:
    if name == "get_weather":
        city = args.get("city", "").lower()
        return WEATHER.get(city, f"город {city!r} не найден")
    if name == "calculate":
        expr = args.get("expression", "")
        if not re.fullmatch(r"[0-9+\-*/(). ]+", expr):
            return "ошибка: небезопасное выражение"
        return str(eval(expr))  # безопасно: regex пустил только цифры и операторы
    return f"ошибка: неизвестный инструмент {name!r}"


def main() -> None:
    client = get_client()
    model = get_model()

    messages = [
        {"role": "user", "content": "Какая погода в Токио и сколько будет 42 * 17? Ответь на оба вопроса."}
    ]
    print(f"model: {model}\n")

    for step in range(4):  # лимит итераций — guardrail (модуль 07)
        r = client.chat.completions.create(model=model, messages=messages, tools=TOOLS, max_tokens=300)
        choice = r.choices[0]
        messages.append(choice.message.model_dump())

        if choice.finish_reason != "tool_calls" or not choice.message.tool_calls:
            print(f"=== ответ (шаг {step + 1}) ===")
            print(choice.message.content or "(пусто)")
            return

        print(f"=== шаг {step + 1}: модель запросила инструменты ===")
        for call in choice.message.tool_calls:
            args = json.loads(call.function.arguments)
            result = run_tool(call.function.name, args)
            print(f"  {call.function.name}({args}) → {result}")
            messages.append({"role": "tool", "tool_call_id": call.id, "content": result})

    print("лимит шагов исчерпан — цикл оборван (модель не сошлась)")


if __name__ == "__main__":
    main()
