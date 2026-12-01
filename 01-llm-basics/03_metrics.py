"""Метрики ответа: latency, ток/с, стоимость.

Две разные «скорости»:
- ощущаемая: completion_tokens / wall-time запроса — то, что чувствует клиент;
- генерации: чистая скорость модели (нативный API Ollama: eval_count / eval_duration,
  см. docs.ollama.com/api). Здесь меряем ощущаемую — она же попадает в SLA.

Запуск из корня репо:
    .venv/bin/python 01-llm-basics/03_metrics.py
"""

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from common.llm import get_client, get_model  # noqa: E402

# Цена за 1M токенов: (input, output), доллары.
# Локальный qwen2.5:7b «бесплатен»: электричество в формулу не входит.
# gpt-4o-mini — референс: «сколько бы стоило в облаке».
PRICING = {
    "qwen2.5:7b": (0.0, 0.0),
    "gpt-4o-mini": (0.15, 0.60),
}
REFERENCE = PRICING["gpt-4o-mini"]


def call_metrics(client, model: str, messages: list[dict], max_tokens: int = 300) -> dict:
    """Один вызов + карточка метрик: wall-time, токены, ощущаемые ток/с."""
    start = time.perf_counter()
    response = client.chat.completions.create(model=model, messages=messages, max_tokens=max_tokens)
    latency = time.perf_counter() - start

    usage = response.usage
    if usage is None:
        raise SystemExit("API не вернул usage — метрики считать нечем (подводный камень #2)")

    return {
        "prompt_tokens": usage.prompt_tokens,
        "completion_tokens": usage.completion_tokens,
        "total_tokens": usage.total_tokens,
        "latency_s": latency,
        "tok_per_s": usage.completion_tokens / latency,
    }


def cost_of_tokens(model: str, prompt_tokens: int, completion_tokens: int) -> float:
    """Стоимость вызова, $: входные и выходные токены по разным ценам (за 1M)."""
    price_in, price_out = PRICING.get(model, REFERENCE)
    return (prompt_tokens * price_in + completion_tokens * price_out) / 1_000_000


def count_prompt_tokens(client, model: str, text: str) -> int:
    """Тот же приём, что в 02_tokens.py: прислали текст, читаем prompt_tokens."""
    response = client.chat.completions.create(
        model=model,
        messages=[{"role": "user", "content": text}],
        max_tokens=1,
    )
    return response.usage.prompt_tokens


def cost_of_prompt(client, model: str, text: str) -> float:
    """Задание модуля: цена промпта = входные токены * цена входа / 1M."""
    price_in, _ = PRICING.get(model, REFERENCE)
    return count_prompt_tokens(client, model, text) * price_in / 1_000_000


def main() -> None:
    client = get_client()
    model = get_model()
    messages = [
        {"role": "user", "content": "Опиши по шагам путь релиза: от коммита до продакшена. 4-5 шагов, кратко."}
    ]

    print(f"model: {model}\n")
    print("=== 3 одинаковых вызова: первый «холодный» (загрузка модели + prefill) ===")
    for i in range(3):
        m = call_metrics(client, model, messages)
        cost_local = cost_of_tokens(model, m["prompt_tokens"], m["completion_tokens"])
        cost_ref = (m["prompt_tokens"] * REFERENCE[0] + m["completion_tokens"] * REFERENCE[1]) / 1_000_000
        print(
            f"запуск {i + 1}: latency={m['latency_s']:>6.2f}s  "
            f"prompt={m['prompt_tokens']:<4} completion={m['completion_tokens']:<4} "
            f"ток/с={m['tok_per_s']:>5.1f}  "
            f"цена: локально ${cost_local:.6f} / если бы gpt-4o-mini ${cost_ref:.6f}"
        )

    print("\n=== cost_of_prompt(text): цена входной стороны ===")
    texts = [
        ("одно предложение", "Какая у тебя максимальная длина контекста?"),
        ("средний (~850 символов)", "Релиз — это не один шаг, а цепочка: коммит, ревью, сборка, стейджинг, продакшен. " * 10),
        ("длинный (~2300 символов)", "Квизометрия — это методика оценки знаний. " * 60),
    ]
    for name, text in texts:
        tokens = count_prompt_tokens(client, model, text)
        price = tokens * REFERENCE[0] / 1_000_000
        print(f"{name:<24} {tokens:>5} токенов  → если бы gpt-4o-mini: ${price:.6f}")
    print(f"\n(локально cost_of_prompt('{model}', text) = $0.00 — формула одна, цена другая)")


if __name__ == "__main__":
    main()
