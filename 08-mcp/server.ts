// Модуль 08: MCP-сервер БЕЗ SDK — «голый» протокол.
// Вся суть «MCP-сервера»: читать строки из stdin, отвечать строками в stdout.
// Сравни с server/src/server.ts (на SDK) — SDK делает ровно то же, но за тебя.
//
// Запуск вручную (из 08-mcp): npm run server-raw
// (stdio — ничего не видно: сервер ждёт JSON-RPC-кадры в stdin)
import { createInterface } from "node:readline";

// «Регистрация» тула = запись в массив. SDK-версия: server.registerTool(...)
const TOOLS = [
  {
    name: "calculator",
    description: "Посчитать арифметическое выражение (+ - * / и скобки)",
    inputSchema: {
      type: "object",
      properties: { expression: { type: "string" } },
      required: ["expression"],
    },
  },
  {
    name: "current_date",
    description: "Текущая дата и время (UTC, ISO 8601)",
    inputSchema: { type: "object", properties: {} },
  },
];

// «Ответ в протокол» = одна строка JSON в stdout (NDJSON)
function reply(obj: any): void {
  process.stdout.write(JSON.stringify(obj) + "\n");
}

// Исполнение тула: модель предложила — код исполняем мы
function runTool(name: string, args: any): string {
  if (name === "calculator") {
    const e = String(args?.expression ?? "");
    if (!/^[0-9+\-*/(). ]+$/.test(e)) return "ошибка: только цифры и + - * / ( )";
    return String(Function(`"use strict"; return (${e})`)());
  }
  if (name === "current_date") return new Date().toISOString();
  return "ошибка: неизвестный инструмент " + name;
}

// «Диспетчер кадров»: один if/else на method.
// SDK внутри держит map<method, handler> — это тот же if/else, только скрытый.
const rl = createInterface({ input: process.stdin });
rl.on("line", (line) => {
  if (!line.trim()) return;
  const f = JSON.parse(line);
  if (f.method === "initialize") {
    reply({
      result: {
        protocolVersion: "2025-06-18",
        capabilities: { tools: {} },
        serverInfo: { name: "playground-raw", version: "1.0.0" },
      },
      jsonrpc: "2.0",
      id: f.id,
    });
  } else if (f.method === "tools/list") {
    reply({ result: { tools: TOOLS }, jsonrpc: "2.0", id: f.id });
  } else if (f.method === "tools/call") {
    reply({
      result: { content: [{ type: "text", text: runTool(f.params.name, f.params.arguments) }] },
      jsonrpc: "2.0",
      id: f.id,
    });
  } else if (f.id !== undefined) {
    // уведомление (без id) — не отвечаем; неизвестный запрос — ошибка по протоколу
    reply({ error: { code: -32601, message: "method not found: " + f.method }, jsonrpc: "2.0", id: f.id });
  }
});
console.error("playground-raw: сервер готов (stdio, без SDK)");
