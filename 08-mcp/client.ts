// Модуль 08: интерактивный клиент (REPL).
// Поднимает «голый» сервер (server-raw) и держит сессию открытой:
// вводишь команду — клиент шлёт JSON-RPC-кадр — сервер отвечает — сессия живёт.
//
// Запуск: npm --prefix 08-mcp run client-repl
// Команды: list | calc <expr> | date | raw <json> | help | exit (или Ctrl-D)
import { spawn } from "node:child_process";
import { createInterface } from "node:readline";
import { dirname } from "node:path";
import { fileURLToPath } from "node:url";

const MCP_DIR = dirname(fileURLToPath(import.meta.url)); // = 08-mcp/

// Чуть «окраски» протокольных строк: [mcp] видно, но не кричит
const USE_COLOR = Boolean(process.stdout.isTTY);
const paint = (code: string, s: string) => (USE_COLOR ? `\x1b[${code}m${s}\x1b[0m` : s);
const tag = () => paint("35", "[mcp]");

// Своё stdio = свой сервер: клиент владеет процессом, который он поднял
const proc = spawn("npx", ["tsx", "server.ts"], {
  cwd: MCP_DIR,
  stdio: ["pipe", "pipe", "inherit"],
});

let nextId = 1;
const pending = new Map<number, (body: any) => void>();
createInterface({ input: proc.stdout! }).on("line", (line) => {
  if (!line.trim()) return;
  const f = JSON.parse(line);
  if (f.id !== undefined && pending.has(f.id)) {
    pending.get(f.id)!(f);
    pending.delete(f.id);
  }
});

function request(method: string, params?: any): Promise<any> {
  const id = nextId++;
  console.log(`  ${tag()} ${paint("36", "→")} ${method}${params ? " " + JSON.stringify(params) : ""}`);
  proc.stdin!.write(JSON.stringify({ jsonrpc: "2.0", id, method, params }) + "\n");
  return new Promise((res) => pending.set(id, res));
}
const notify = (method: string) => proc.stdin!.write(JSON.stringify({ jsonrpc: "2.0", method }) + "\n");

// Handshake — те же 3 кадра, что раньше
const init = await request("initialize", {
  protocolVersion: "2025-06-18",
  capabilities: {},
  clientInfo: { name: "repl-client", version: "1.0.0" },
});
notify("notifications/initialized");
console.log(`  ${tag()} ${paint("32", "←")} сервер: ${init.result.serverInfo.name} ${init.result.serverInfo.version}`);
console.log("готово. Команды: help (или Ctrl-D для выхода)\n");

const rl = createInterface({ input: process.stdin, output: process.stdout, prompt: "mcp> " });
let busy = false;

function done(text?: string) {
  if (text) console.log(`  ${tag()} ${paint("32", "←")} ${text}`);
  busy = false;
  rl.prompt();
}

function cmd(line: string) {
  const t = line.trim();
  if (!t) return rl.prompt();
  if (busy) {
    console.log("  … сервер ещё отвечает");
    return rl.prompt();
  }
  switch (true) {
    case t === "exit" || t === "q":
      console.log(`  ${tag()} ${paint("2", "выход: сессия закрыта, мой сервер остановлен (сервер в другом терминале не тронут)")}`);
      proc.kill();
      rl.close();
      process.exit(0);
      break;
    case t === "help":
      console.log(
        "list          — tools/list: какие тулы у сервера\ncalc <expr>   — tools/call calculator\ndate          — tools/call current_date\nraw <json>    — отправить любой JSON-RPC кадр как есть (для экспериментов)\nexit / q      — закрыть сессию (то же самое — Ctrl-D)",
      );
      break;
    case t === "list":
      busy = true;
      request("tools/list").then((r) => done("тулы: " + r.result.tools.map((x: any) => x.name).join(", ")));
      break;
    case t === "date":
      busy = true;
      request("tools/call", { name: "current_date", arguments: {} }).then((r) => done(r.result.content[0].text));
      break;
    case t.startsWith("calc "):
      busy = true;
      request("tools/call", { name: "calculator", arguments: { expression: t.slice(5) } }).then((r) =>
        done(r.result.content[0].text),
      );
      break;
    case t.startsWith("raw "):
      try {
        const f = JSON.parse(t.slice(4));
        if (typeof f.method === "string" && f.method.startsWith("notifications/")) {
          // уведомление: без id, ответа не ждём
          console.log(`  ${tag()} ${paint("36", "→")} (raw) ${JSON.stringify(f)}`);
          proc.stdin!.write(JSON.stringify(f) + "\n");
        } else {
          f.id = f.id ?? nextId++;
          console.log(`  ${tag()} ${paint("36", "→")} (raw) ${JSON.stringify(f)}`);
          proc.stdin!.write(JSON.stringify(f) + "\n");
          busy = true;
          pending.set(f.id, (r) => done(JSON.stringify(r.result ?? r.error)));
        }
      } catch {
        console.log("  ! это не JSON");
      }
      break;
    default:
      console.log("  ? не понимаю. help — список команд");
  }
  if (!busy) rl.prompt();
}

rl.on("line", cmd);
rl.on("close", () => {
  proc.kill();
  process.exit(0);
});
rl.prompt();
