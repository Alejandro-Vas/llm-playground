"""Tool loop: модель предлагает вызов, мы выполняем, возвращаем результат.

Та же механика, что в модуле 03 (function calling), но в цикле
с лимитом шагов. Файл 02 (ReAct) добавляет «размышление» текстом.

Запуск из корня репо:
    .venv/bin/python 07-agents/01_tool_loop.py
"""

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from common.llm import get_client, get_model  # noqa: E402

MAX_STEPS = 5
REPO_ROOT = Path(__file__).resolve().parent.parent

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "calculate",
            "description": "Посчитать арифметическое выражение",
            "parameters": {
                "type": "object",
                "properties": {"expression": {"type": "string"}},
                "required": ["expression"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_files",
            "description": "Найти файлы в репо по подстроке в имени",
            "parameters": {
                "type": "object",
                "properties": {"pattern": {"type": "string"}},
                "required": ["pattern"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "web_search",
            "description": "Фейковый веб-поиск: canned-ответы (демо интерфейса, не реальный веб)",
            "parameters": {
                "type": "object",
                "properties": {"query": {"type": "string"}},
                "required": ["query"],
            },
        },
    },
]

WEB_CACHE = {
    "llm": "LLM (Large Language Model) — модель, предсказывающая следующий токен; обучена на текстах.",
}


def run_tool(name: str, args: dict) -> str:
    if name == "calculate":
        expr = args.get("expression", "")
        if re.fullmatch(r"[0-9+\-*/(). ]+", expr):
            return str(eval(expr))
        return "ошибка: только цифры и + - * / ( )"
    if name == "search_files":
        pattern = args.get("pattern", "")
        hits = [
            str(p.relative_to(REPO_ROOT))
            for p in REPO_ROOT.rglob(f"*{pattern}*")
            if ".venv" not in p.parts and "node_modules" not in p.parts
        ][:10]
        return "\n".join(hits) or "ничего не найдено"
    if name == "web_search":
        for key, val in WEB_CACHE.items():
            if key in args.get("query", "").lower():
                return val
        return "нет результатов (фейковый поиск знает мало)"
    return f"ошибка: неизвестный инструмент {name!r}"


def main() -> None:
    client = get_client()
    model = get_model()
    messages = [
        {"role": "system", "content": "Ты ассистент с инструментами. Используй их для решения задачи, затем дай финальный ответ."},
        {"role": "user", "content": "Две задачи: 1) посчитай 123 * 456. 2) найди в репо файлы, в имени которых есть 'demo'. Используй инструменты."},
    ]

    print(f"model: {model}, max {MAX_STEPS} шагов\n")
    for step in range(1, MAX_STEPS + 1):
        r = client.chat.completions.create(model=model, messages=messages, tools=TOOLS, max_tokens=300)
        choice = r.choices[0]
        messages.append(choice.message.model_dump())

        if choice.finish_reason != "tool_calls" or not choice.message.tool_calls:
            print(f"=== финальный ответ (шаг {step}) ===")
            print(choice.message.content or "(пусто)")
            return

        print(f"--- шаг {step}: вызовы инструментов ---")
        for call in choice.message.tool_calls:
            args = json.loads(call.function.arguments)
            result = run_tool(call.function.name, args)
            print(f"  {call.function.name}({args}) → {result[:100].replace(chr(10), ' | ')}")
            messages.append({"role": "tool", "tool_call_id": call.id, "content": result})

    print(f"остановлено: {MAX_STEPS} шагов исчерпано (guardrail), модель не сошлась")


if __name__ == "__main__":
    main()
