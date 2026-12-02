"""LLM + MCP: полный цикл «ты → модель → MCP-сервер → модель → ты».

Этот скрипт — сам MCP-клиент (как OpenCode/Claude в проде):
- поднимает MCP-сервер (server-raw) по stdio;
- handshake + tools/list: тулы приходят С СЕРВЕРА (ничего не хардкодим);
- схемы тулов транслирует в формат OpenAI tools;
- ты пишешь в терминале (например, «сколько будет 2 * 8?»), модель
  возвращает tool_calls → скрипт шлёт tools/call в сервер по stdin →
  результат уходит модели сообщением role:"tool" → финальный ответ.

Запуск из корня репо (нужен Ollama):
    .venv/bin/python 08-mcp/llm_repl.py
"""

import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from common.llm import get_client, get_model  # noqa: E402

MCP_DIR = Path(__file__).resolve().parent

# --- лёгкая «окраска» протокольных строк: [mcp] виден, но не кричит ---
USE_COLOR = sys.stdout.isatty()  # в пайп/лог цвета не выводим


def paint(code: str, text: str) -> str:
    return f"\033[{code}m{text}\033[0m" if USE_COLOR else text


def mcp_req(text: str) -> None:
    print(f"  {paint('35', '[mcp]')} {paint('36', '→')} {text}")


def mcp_resp(text: str) -> None:
    print(f"  {paint('35', '[mcp]')} {paint('32', '←')} {text}")


class McpClient:
    """Минимальный MCP-клиент по stdio (~30 строк). Зеркало client.ts на Python:
    строки JSON в stdin → строки JSON из stdout (NDJSON)."""

    def __init__(self) -> None:
        self.proc = subprocess.Popen(
            ["npx", "tsx", "server.ts"],
            cwd=MCP_DIR,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=None,  # логи сервера (console.error) — в наш терминал
            text=True,
        )
        self.next_id = 0

    def _request(self, method: str, params: dict | None = None) -> dict:
        self.next_id += 1
        frame = {"jsonrpc": "2.0", "id": self.next_id, "method": method}
        if params is not None:
            frame["params"] = params
        self.proc.stdin.write(json.dumps(frame) + "\n")
        self.proc.stdin.flush()
        resp = json.loads(self.proc.stdout.readline())
        return resp.get("result", resp.get("error"))

    def _notify(self, method: str) -> None:
        self.proc.stdin.write(json.dumps({"jsonrpc": "2.0", "method": method}) + "\n")
        self.proc.stdin.flush()

    def start(self) -> list[dict]:
        """Handshake + discovery → тулы в формате OpenAI tools."""
        mcp_req("initialize")
        init = self._request(
            "initialize",
            {
                "protocolVersion": "2025-06-18",
                "capabilities": {},
                "clientInfo": {"name": "llm-repl", "version": "1.0.0"},
            },
        )
        info = init["serverInfo"]
        mcp_resp(f"сервер: {info['name']} {info['version']}")
        self._notify("notifications/initialized")
        mcp_req("tools/list")
        tools = self._request("tools/list")["tools"]
        mcp_resp("тулы: " + ", ".join(t["name"] for t in tools))
        # MCP inputSchema ≈ OpenAI parameters: почти прямое соответствие
        return [
            {
                "type": "function",
                "function": {
                    "name": t["name"],
                    "description": t.get("description", ""),
                    "parameters": t.get("inputSchema", {"type": "object", "properties": {}}),
                },
            }
            for t in tools
        ]

    def call_tool(self, name: str, args: dict) -> str:
        result = self._request("tools/call", {"name": name, "arguments": args})
        return result["content"][0]["text"]

    def close(self) -> None:
        self.proc.kill()


def main() -> None:
    llm = get_client()
    model = get_model()
    mcp = McpClient()
    tools = mcp.start()
    tool_names = [t["function"]["name"] for t in tools]

    print(f"model: {model}")
    print("спрашивай — попробуй «сколько будет 2 * 8?» (Ctrl-D — выход)\n")

    messages: list[dict] = []
    while True:
        try:
            user = input(f"{paint('33', 'ты>')} ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if not user:
            continue
        messages.append({"role": "user", "content": user})

        # tool loop (модуль 03/07): модель может запросить тул несколько раз
        for step in range(4):
            r = llm.chat.completions.create(model=model, messages=messages, tools=tools, max_tokens=300)
            choice = r.choices[0]
            messages.append(choice.message.model_dump())
            if choice.finish_reason != "tool_calls" or not choice.message.tool_calls:
                print(f"{paint('1', 'модель>')} {choice.message.content or ''}\n")
                break
            for call in choice.message.tool_calls:
                args = json.loads(call.function.arguments)
                mcp_req(f"tools/call {call.function.name} {json.dumps(args, ensure_ascii=False)} {paint('2', '· модель')}")
                result = mcp.call_tool(call.function.name, args)
                mcp_resp(result)
                messages.append({"role": "tool", "tool_call_id": call.id, "content": result})
        else:
            print("  (лимит шагов исчерпан — стоп, guardrail из модуля 07)")

    mcp.close()
    print(f"{paint('35', '[mcp]')} {paint('2', 'сервер остановлен — пока')}")


if __name__ == "__main__":
    main()
