"""Retries с exponential backoff + token-budget на задачу.

Без реального LLM: flaky-клиент, который падает 2 из 3 раз.
Детерминировано и мгновенно — поведение видны на пальцах.

Запуск из корня репо:
    .venv/bin/python 12-observability/02_retries_budget.py
"""

import time


class APIError(Exception):
    def __init__(self, status: int, message: str = "") -> None:
        super().__init__(message or f"HTTP {status}")
        self.status = status


class BudgetExceeded(Exception):
    pass


RETRYABLE = {429, 500, 502, 503, 504}  # «сервер занят/упал» — ретраим; 400 — нет


def retry_with_backoff(fn, max_retries: int = 4, base_delay: float = 0.05):
    """Exponential backoff: base_delay * 2**attempt между попытками."""
    last: Exception | None = None
    for attempt in range(max_retries + 1):
        try:
            return fn()
        except APIError as e:
            last = e
            if e.status not in RETRYABLE or attempt == max_retries:
                raise
            delay = base_delay * 2**attempt
            print(f"    HTTP {e.status} → ретраи через {delay:.2f}s (попытка {attempt + 2})")
            time.sleep(delay)
    raise last  # недостижимо, но для тишины типов


class Budget:
    """«Задача не дороже N токенов»: проверка ДО и ПОСЛЕ каждого вызова."""

    def __init__(self, max_tokens: int) -> None:
        self.max = max_tokens
        self.spent = 0

    def check_call(self, prompt_tokens: int, completion_tokens: int) -> None:
        if self.spent + prompt_tokens > self.max:
            raise BudgetExceeded(
                f"бюджет {self.max} токенов: prompt={prompt_tokens} не помещается "
                f"(уже потрачено {self.spent})"
            )
        self.spent += prompt_tokens + completion_tokens
        if self.spent > self.max:
            raise BudgetExceeded(f"бюджет {self.max} исчерпан после вызова (потрачено {self.spent})")


class FlakyLLM:
    """Первые 2 вызова — 429/500, третий — успех."""

    def __init__(self) -> None:
        self.calls = 0

    def complete(self, prompt: str, prompt_tokens: int, completion_tokens: int) -> str:
        self.calls += 1
        if self.calls == 1:
            raise APIError(429, "rate limit exceeded")
        if self.calls == 2:
            raise APIError(500, "internal error")
        return f"ок ({prompt[:20]}…)"


def fake_call(budget: Budget, prompt_tokens: int, completion_tokens: int) -> str:
    """Один «вызов LLM» под бюджетом."""
    budget.check_call(prompt_tokens, completion_tokens)
    return "ок"


def main() -> None:
    print("=== демо 1: retries (flaky LLM) ===")
    flaky = FlakyLLM()
    result = retry_with_backoff(lambda: flaky.complete("привет", 10, 20))
    print(f"  успех на {flaky.calls}-й попытке: {result!r}\n")

    print("=== демо 1b: неретраимая ошибка (400) ===")
    try:
        retry_with_backoff(lambda: (_ for _ in ()).throw(APIError(400, "bad request")))
    except APIError as e:
        print(f"  400 поднят сразу, без ретраев: {e}\n")

    print("=== демо 2: бюджет 4000 токенов на задачу из 3 вызовов по 2000 ===")
    budget = Budget(max_tokens=4000)
    steps = 0
    for i in range(3):
        steps += 1
        try:
            fake_call(budget, prompt_tokens=1500, completion_tokens=500)
            print(f"  вызов {i + 1}: ок (потрачено {budget.spent})")
        except BudgetExceeded as e:
            print(f"  вызов {i + 1}: ОСТАНОВЛЕНО — {e}")
            break
    print(f"\n  сделано вызовов: {steps} из 3 — бюджет закрыл задачу до разгона")


if __name__ == "__main__":
    main()
