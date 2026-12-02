"""Tracing: анатомия вызова (токены, латенси, стоимость) + отчёт за сессию.

Запуск из корня репо:
    .venv/bin/python 12-observability/01_tracing.py
Результат: 12-observability/traces/session-<timestamp>.json
"""

import json
import sys
import time
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from time import perf_counter

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from common.llm import get_client, get_model  # noqa: E402

PRICE_IN, PRICE_OUT = 0.15, 0.60  # $/1M, референс (gpt-4o-mini); локально = 0


@dataclass
class Span:
    name: str
    start: float
    end: float | None = None
    meta: dict = field(default_factory=dict)

    @property
    def duration(self) -> float:
        return (self.end or perf_counter()) - self.start


class Tracer:
    """Собирает спаны; вложенность — стек (агент = родитель с детьми)."""

    def __init__(self) -> None:
        self.spans: list[Span] = []
        self._stack: list[Span] = []

    @contextmanager
    def span(self, name: str):
        s = Span(name=name, start=perf_counter())
        self.spans.append(s)
        self._stack.append(s)
        try:
            yield s
        finally:
            s.end = perf_counter()
            self._stack.pop()

    def llm(self, name: str, fn):
        """Обёртка вызова LLM: latency, токены, стоимость — в спан."""
        with self.span(name) as s:
            t0 = perf_counter()
            response = fn()
            s.meta["latency_s"] = round(perf_counter() - t0, 3)
            usage = response.usage
            if usage:
                s.meta["prompt_tokens"] = usage.prompt_tokens
                s.meta["completion_tokens"] = usage.completion_tokens
                s.meta["cost_usd"] = round(
                    usage.prompt_tokens * PRICE_IN / 1e6
                    + usage.completion_tokens * PRICE_OUT / 1e6,
                    8,
                )
            return response

    def report(self) -> dict:
        total_cost = sum(s.meta.get("cost_usd", 0) for s in self.spans)
        total_tokens = sum(
            s.meta.get("completion_tokens", 0) + s.meta.get("prompt_tokens", 0)
            for s in self.spans
        )
        return {
            "task": "демо: мини-агент (research → draft → review)",
            "spans": [
                {"name": s.name, "duration_s": round(s.duration, 3), **s.meta}
                for s in self.spans
            ],
            "totals": {"tokens": total_tokens, "cost_usd": round(total_cost, 8)},
        }


def main() -> None:
    client = get_client()
    model = get_model()
    tr = Tracer()

    def ask(prompt: str, max_tokens: int = 120):
        return lambda: client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": prompt}],
            max_tokens=max_tokens,
        )

    with tr.span("задача: заметка о стриминге для команды"):
        r1 = tr.llm("step1: research", ask("Одно предложение: что такое стриминг в веб-приложениях?"))
        research = r1.choices[0].message.content or ""
        r2 = tr.llm(
            "step2: draft",
            ask(f"Напиши заметку для команды (2 предложения) по материалам: {research}"),
        )
        draft = r2.choices[0].message.content or ""
        tr.llm("step3: review", ask(f"Сократи заметку вдвое: {draft}"))

    rep = tr.report()
    out_dir = Path(__file__).parent / "traces"
    out_dir.mkdir(exist_ok=True)
    path = out_dir / f"session-{time.strftime('%Y%m%d-%H%M%S')}.json"
    path.write_text(json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")

    print("=== трек ===")
    for s in rep["spans"]:
        tokens = s.get("prompt_tokens", 0) + s.get("completion_tokens", 0)
        cost = s.get("cost_usd", 0)
        print(
            f"  {s['name']:<28} {s.get('latency_s', 0):>6.2f}s  "
            f"tokens={tokens:<5} cost=${cost:.8f}"
        )
    print(f"\nитоги: {rep['totals']['tokens']} токенов, ${rep['totals']['cost_usd']:.8f}")
    print(f"JSON-отчёт: {path}")


if __name__ == "__main__":
    main()
