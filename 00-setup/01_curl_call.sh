#!/usr/bin/env bash
# Первый запрос к LLM: сырой HTTP в OpenAI-совместимом формате, без SDK.
set -euo pipefail

cd "$(dirname "$0")/.."

read_env() {
  [[ -f .env ]] && grep -E "^$1=" .env | cut -d= -f2- || true
}

BASE_URL="$(read_env LLM_BASE_URL)"
BASE_URL="${BASE_URL:-http://localhost:11434/v1}"
MODEL="$(read_env LLM_MODEL)"
MODEL="${MODEL:-qwen2.5:7b}"

echo "source: ${BASE_URL}"
echo "model:  ${MODEL}"
echo

curl -sS "${BASE_URL}/chat/completions" \
  -H "Content-Type: application/json" \
  -d "{
    \"model\": \"${MODEL}\",
    \"messages\": [
      {\"role\": \"user\", \"content\": \"Ответь одним предложением: кто ты и какая ты модель?\"}
    ]
  }" | python3 -m json.tool
