"""ReAct: Thought → Action → Observation — «размышление» текстом.

Те же инструменты, что в файле 01, но модель не использует API tool_calls:
она пишет вызовы текстом (Thought/Action/Action Input), мы парсим,
выполняем и подсовываем Observation. Цикл до Final Answer.

Запуск из корня репо:
    .venv/bin/python 07-agents/02_react.py
"""

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from common.llm import get_client, get_model  # noqa: E402

MAX_STEPS = 5
REPO_ROOT = Path(__file__).resolve().parent.parent

PROMPT = """Ты — агент. Решай задачу пошагово.

Доступные инструменты:
- calculate(expression) — арифметика
- search_files(pattern) — поиск файлов в репо по подстроке в имени
- web_search(query) — фейковый веб-поиск

Строго держи формат:
Thought: что делаю и почему
Action: имя инструмента
Action Input: {"аргумент": "значение"}
Observation: (подставим мы)

Повторяй, пока задача не решена, затем:
Final Answer: ответ
"""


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
        if "llm" in args.get("query", "").lower():
            return "LLM — модель, предсказывающая следующий токен."
        return "нет результатов"
    return f"ошибка: неизвестный инструмент {name!r}"


def parse_action(text: str) -> tuple[str, dict] | None:
    """Последняя пара Action/Action Input в тексте модели."""
    m = re.search(r"Action:\s*(\w+)\s*\nAction Input:\s*(\{.*?\})", text, re.DOTALL)
    if not m:
        return None
    try:
        return m.group(1), json.loads(m.group(2))
    except json.JSONDecodeError:
        return None


def main() -> None:
    client = get_client()
    model = get_model()
    task = "Посчитай 89 * 12 и найди файлы, в имени которых есть 'sse'. Используй инструменты."

    history = PROMPT + f"\nЗадача: {task}\n\nThought: "
    print(f"model: {model}, max {MAX_STEPS} шагов\n")

    for step in range(1, MAX_STEPS + 1):
        r = client.chat.completions.create(
            model=model, messages=[{"role": "user", "content": history}], max_tokens=500
        )
        text = r.choices[0].message.content or ""
        print(f"--- шаг {step} ---\n{text}\n")

        if "Final Answer:" in text:
            print("=== готово: модель дала финальный ответ ===")
            return

        action = parse_action(text)
        if not action:
            print(
                "действие не распарсилось (дрейф формата) — стоп. "
                "Поэтому текстовый ReAct хрупок: API tool_calls (файл 01) надёжнее."
            )
            return

        name, args = action
        observation = run_tool(name, args)
        history += text + f"\nObservation: {observation}\n\nThought: "

    print(f"остановлено: {MAX_STEPS} шагов (guardrail)")


if __name__ == "__main__":
    main()
