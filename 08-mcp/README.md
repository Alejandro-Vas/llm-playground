# Модуль 08 — MCP: свой сервер на TypeScript

🎯 Флагманский проект. Model Context Protocol (MCP) — стандарт
подключения инструментов к любому LLM-клиенту.

## Теория

### MCP = «USB-C для LLM»
До MCP: для каждого клиента (Claude Desktop, OpenCode, ...) — свой
формат «приклеивания» тулов. MCP: один протокол, один сервер —
подключается любой клиент. Как USB-C: один разъём, любое устройство.

### Transports
- **stdio** — клиент запускает сервер как subprocess и говорит через
  stdin/stdout. Просто, локально, без портов. (Наш случай.)
- **streamable HTTP** — сервер как сервис, удалённые клиенты.

### Протокол
JSON-RPC 2.0: `{"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}}`.
Handshake: `initialize` → сервер отвечает capabilities
→ `notifications/initialized` → рабочие вызовы. По stdio —
один JSON на строку (NDJSON).

### tools vs resources vs prompts

| Понятие | Что это | Аналогия |
| --- | --- | --- |
| tools | функции, которые может вызвать модель | API-эндпоинт |
| resources | данные, которые читает клиент (доки, файлы) | эндпоинт с данными |
| prompts | готовые промпты для пользователя | сниппет с параметрами |

### Почему MCP лучше, чем «приклеить тулы в промпт»
- **discovery**: клиент сам запрашивает `tools/list` — без хардкода;
- **стандарт**: один сервер на Claude, OpenCode, Cursor...;
- **разделение**: код тулов не смешивается с промптом приложения;
- **права**: клиент может разрешать/запрещать отдельные тулы.

## Файлы

| Файл | Что это |
| --- | --- |
| `server/src/server.ts` | MCP-сервер: 3 тула (search_docs, calculator, current_date) |
| `client/src/client.ts` | минимальный клиент **без SDK**: сырые JSON-RPC-кадры по stdio |
| `package.json`, `tsconfig.json` | зависимости и скрипты |

## Запуск

```bash
npm install
npm run client   # клиент поднимает сервер и читает протокол
```

## Подключение к OpenCode (opencode.jsonc)

```json
"mcp": {
  "playground": {
    "type": "local",
    "command": ["npm", "--prefix", "08-mcp", "run", "server"]
  }
}
```

После рестарта сессии тулы из `tools/list` доступны в живой сессии.
