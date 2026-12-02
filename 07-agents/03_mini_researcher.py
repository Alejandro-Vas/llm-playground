"""Мини-агент «исследователь»: ходит по файлам репо, отвечает со ссылками.

Guardrails (задание модуля):
- max итераций;
- confinement: только пути внутри репо;
- deny-список: .env, .venv, node_modules, .git — не читаем.

Запуск из корня репо:
    .venv/bin/python 07-agents/03_mini_researcher.py
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from common.llm import get_client, get_model  # noqa: E402

MAX_STEPS = 8
REPO_ROOT = Path(__file__).resolve().parent.parent
DENY_PARTS = {".venv", "node_modules", ".git"}
DENY_NAMES = {".env"}

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "list_dir",
            "description": "Список содержимого каталога (относительный путь от корня репо)",
            "parameters": {
                "type": "object",
                "properties": {"path": {"type": "string", "description": "например '04-streaming'"}},
                "required": ["path"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "read_file",
            "description": "Прочитать файл (первые 1500 символов)",
            "parameters": {
                "type": "object",
                "properties": {"path": {"type": "string"}},
                "required": ["path"],
            },
        },
    },
]


def safe_path(rel: str) -> Path | None:
    """Guardrail: путь обязан быть внутри репо и не в deny-списке."""
    p = (REPO_ROOT / rel).resolve()
    if not str(p).startswith(str(REPO_ROOT)):
        return None
    if any(part in DENY_PARTS for part in p.parts) or p.name in DENY_NAMES:
        return None
    return p


def run_tool(name: str, args: dict) -> str:
    if name == "list_dir":
        p = safe_path(args.get("path", "."))
        if p is None or not p.is_dir():
            return "ошибка: нет доступа или каталог не найден"
        return "\n".join(x.name for x in sorted(p.iterdir()))[:1500]
    if name == "read_file":
        p = safe_path(args.get("path", ""))
        if p is None or not p.is_file():
            return "ошибка: нет доступа или файл не найден"
        return p.read_text(encoding="utf-8", errors="replace")[:1500]
    return f"ошибка: неизвестный инструмент {name!r}"


def main() -> None:
    client = get_client()
    model = get_model()
    messages = [
        {"role": "system", "content": "Ты исследователь репозитория llm-playground. Изучи файлы инструментами, затем ответь со ссылками на файлы."},
        {"role": "user", "content": "О чём модуль 04-streaming и сколько в нём запускаемых файлов? Ссылайся на файлы."},
    ]

    print(f"model: {model}, max {MAX_STEPS} шагов\n")
    for step in range(1, MAX_STEPS + 1):
        r = client.chat.completions.create(model=model, messages=messages, tools=TOOLS, max_tokens=400)
        choice = r.choices[0]
        messages.append(choice.message.model_dump())

        if choice.finish_reason != "tool_calls" or not choice.message.tool_calls:
            print(f"=== ответ (шаг {step}) ===")
            print(choice.message.content or "(пусто)")
            return

        print(f"--- шаг {step} ---")
        for call in choice.message.tool_calls:
            args = json.loads(call.function.arguments)
            result = run_tool(call.function.name, args)
            shown = args.get("path", args.get("query", ""))
            print(f"  {call.function.name}({shown!r}) → {result[:80].replace(chr(10), ' | ')}...")
            messages.append({"role": "tool", "tool_call_id": call.id, "content": result})

    print(f"остановлено: {MAX_STEPS} шагов (guardrail)")


if __name__ == "__main__":
    main()
