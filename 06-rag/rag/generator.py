"""Генерация: ответ по найденному контексту, с цитатами источников."""

from common.llm import get_client, get_model


def generate(query: str, contexts: list[dict]) -> str:
    """contexts: [{"text", "source", "score"}, ...] → нумерованный контекст."""
    numbered = "\n\n".join(
        f"[{i + 1}] (источник: {c['source']})\n{c['text']}" for i, c in enumerate(contexts)
    )
    prompt = (
        "Ответь на вопрос, опираясь ТОЛЬКО на контекст ниже. "
        "Цитируй источники в виде [1], [2]. Если ответа в контексте нет — "
        "скажи об этом честно, не выдумывай.\n\n"
        f"Контекст:\n{numbered}\n\nВопрос: {query}"
    )
    r = get_client().chat.completions.create(
        model=get_model(),
        messages=[{"role": "user", "content": prompt}],
        max_tokens=300,
    )
    return r.choices[0].message.content or ""
