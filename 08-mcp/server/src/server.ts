// Модуль 08: MCP-сервер с тремя тулами.
// Протокольные кадры идут по stdout — логи только в stderr.
import { McpServer } from "@modelcontextprotocol/sdk/server/mcp.js";
import { StdioServerTransport } from "@modelcontextprotocol/sdk/server/stdio.js";
import { readdirSync, readFileSync } from "node:fs";
import { join, resolve } from "node:path";
import { z } from "zod";

// cwd при `npm run server` = 08-mcp → корень репо на уровень выше
const REPO_ROOT = resolve(process.cwd(), "..");
const DOCS_DIR = join(REPO_ROOT, "06-rag", "data", "docs");

const server = new McpServer({ name: "playground-mcp", version: "1.0.0" });

// Тул 1: поиск по докам репо (dogfooding: тот же корпус, что у RAG)
server.registerTool(
  "search_docs",
  {
    title: "Search docs",
    description: "Поиск по докам llm-playground (подстрока, без учёта регистра)",
    inputSchema: { query: z.string().describe("запрос поиска") },
  },
  async ({ query }) => {
    const q = query.toLowerCase();
    const files = readdirSync(DOCS_DIR).filter((f) => f.endsWith(".md"));
    const hits: string[] = [];
    for (const f of files) {
      const text = readFileSync(join(DOCS_DIR, f), "utf-8");
      const idx = text.toLowerCase().indexOf(q);
      if (idx >= 0) {
        const snippet = text.slice(Math.max(0, idx - 60), idx + q.length + 90).replace(/\n/g, " ");
        hits.push(`${f}: …${snippet}…`);
      }
    }
    return { content: [{ type: "text", text: hits.slice(0, 5).join("\n") || "ничего не найдено" }] };
  },
);

// Тул 2: калькулятор
server.registerTool(
  "calculator",
  {
    title: "Calculator",
    description: "Посчитать арифметическое выражение (+ - * / и скобки)",
    inputSchema: { expression: z.string() },
  },
  async ({ expression }) => {
    if (!/^[0-9+\-*/(). ]+$/.test(expression)) {
      return { content: [{ type: "text", text: "ошибка: только цифры и + - * / ( )" }] };
    }
    const result = Function(`"use strict"; return (${expression})`)();
    return { content: [{ type: "text", text: String(result) }] };
  },
);

// Тул 3: текущая дата
server.registerTool(
  "current_date",
  {
    title: "Current date",
    description: "Текущая дата и время (UTC, ISO 8601)",
    inputSchema: {},
  },
  async () => ({ content: [{ type: "text", text: new Date().toISOString() }] }),
);

const transport = new StdioServerTransport();
await server.connect(transport);
console.error("playground-mcp: сервер готов (stdio)");
