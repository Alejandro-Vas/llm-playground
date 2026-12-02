// Модуль 08: минимальный MCP-клиент БЕЗ SDK.
// Сырые JSON-RPC 2.0 кадры по stdio: один JSON на строку (NDJSON).
//
// Последовательность кадров:
//   → initialize               (клиент «приветствует»: версия, capabilities)
//   ← ответ initialize         (capabilities сервера)
//   → notifications/initialized
//   → tools/list               (спрашиваем: какие тулы есть?)
//   ← список тулов
//   → tools/call calculator    (вызываем тул)
//   ← результат
import { spawn } from "node:child_process";
import { resolve } from "node:path";
import { createInterface } from "node:readline";

// cwd при `npm run client` = 08-mcp
const MCP_DIR = resolve(process.cwd());
const serverProc = spawn("npx", ["tsx", "server/src/server.ts"], {
  cwd: MCP_DIR,
  stdio: ["pipe", "pipe", "inherit"], // stderr сервера — в наш терминал (его логи)
});

let nextId = 1;
const pending = new Map<number, (body: any) => void>();

const rl = createInterface({ input: serverProc.stdout! });
rl.on("line", (line) => {
  if (!line.trim()) return;
  const frame = JSON.parse(line);
  console.error(`[client] ← ${line.slice(0, 160)}`);
  if (frame.id !== undefined && pending.has(frame.id)) {
    pending.get(frame.id)!(frame);
    pending.delete(frame.id);
  }
});

function request(method: string, params?: any): Promise<any> {
  const id = nextId++;
  const frame = JSON.stringify({ jsonrpc: "2.0", id, method, params });
  serverProc.stdin!.write(frame + "\n");
  console.error(`[client] → ${frame.slice(0, 160)}`);
  return new Promise((res) => pending.set(id, res));
}

function notify(method: string, params?: any): void {
  serverProc.stdin!.write(JSON.stringify({ jsonrpc: "2.0", method, params }) + "\n");
}

const init = await request("initialize", {
  protocolVersion: "2025-06-18",
  capabilities: {},
  clientInfo: { name: "minimal-client", version: "1.0.0" },
});
console.error(`\n[client] сервер приветствует: ${JSON.stringify(init.result?.serverInfo)}`);
notify("notifications/initialized");

const tools = await request("tools/list");
console.error(`\n[client] тулы: ${tools.result.tools.map((t: any) => t.name).join(", ")}`);

const calc = await request("tools/call", {
  name: "calculator",
  arguments: { expression: "42 * 17" },
});
console.error(`\n[client] calculator(42 * 17) → ${JSON.stringify(calc.result?.content)}`);

serverProc.kill();
console.error("\n[client] готово: весь протокол — ~5 JSON-кадров.");
