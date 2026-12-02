"""Генерация: ответ по найденному контексту, с цитатами источников."""

from common.llm import get_client, get_model


def _build_prompt(query: str, contexts: list[dict]) -> str:
    """contexts: [{"text", "source", "score"}, ...] → нумерованный контекст."""
    numbered = "\n\n".join(
        f"[{i + 1}] (источник: {c['source']})\n{c['text']}" for i, c in enumerate(contexts)
    )
    return (
        "Ответь на вопрос, опираясь ТОЛЬКО на контекст ниже. "
        "Цитируй источники в виде [1], [2]. Если ответа в контексте нет — "
        "скажи об этом честно, не выдумывай.\n\n"
        f"Контекст:\n{numbered}\n\nВопрос: {query}"
    )


def generate(query: str, contexts: list[dict]) -> str:
    r = get_client().chat.completions.create(
        model=get_model(),
        messages=[{"role": "user", "content": _build_prompt(query, contexts)}],
        max_tokens=300,
    )
    return r.choices[0].message.content or ""


def generate_stream(query: str, contexts: list[dict]):
    """То же, но токенами — для SSE-стрима в браузер."""
    stream = get_client().chat.completions.create(
        model=get_model(),
        messages=[{"role": "user", "content": _build_prompt(query, contexts)}],
        max_tokens=300,
        stream=True,
    )
    for chunk in stream:
        if not chunk.choices:
            continue
        delta = chunk.choices[0].delta.content
        if delta:
            yield delta
