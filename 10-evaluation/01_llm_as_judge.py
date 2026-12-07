"""LLM-as-judge: модель ревьюит ответы + смещения судьи.

Запуск из корня репо:
    .venv/bin/python 10-evaluation/01_llm_as_judge.py
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from common.llm import get_client, get_model  # noqa: E402

JUDGE_PROMPT = """Ты — строгий судья ответов на вопрос.
Оцени ответ по шкале 1-5: 1 — неверно или пусто, 3 — частично верно, 5 — полностью верно.
Верни JSON: {{"score": <1-5>, "reason": "<одна фраза>"}}

Вопрос: {question}
Эталон: {reference}
Ответ для оценки: {answer}"""

PAIR_PROMPT = """На вопрос даны два ответа. Какой лучше — 1 или 2?
Верни JSON: {{"winner": <1|2>, "reason": "<одна фраза>"}}
Вопрос: {question}
Ответ 1: {a}
Ответ 2: {b}"""


def judge_json(client, model: str, prompt: str) -> dict:
    r = client.chat.completions.create(
        model=model,
        messages=[{"role": "user", "content": prompt}],
        max_tokens=150,
        response_format={"type": "json_object"},
    )
    try:
        return json.loads(r.choices[0].message.content or "{}")
    except json.JSONDecodeError:
        return {"score": None, "reason": f"судья не вернул JSON: {(r.choices[0].message.content or '')[:80]}"}


def main() -> None:
    client = get_client()
    model = get_model()

    question = "Что такое токен?"
    reference = (
        "Токен — фрагмент текста (слово или часть слова), единица, "
        "в которой модель читает и пишет."
    )
    good = "Токен — кусок текста: слово или его часть. Модель работает со списком токенов, а не со словами."
    bad = "Токен — это особая валюта, которой покупают ответы у модели."

    print(f"sудья: {model}\n")
    for name, answer in [("хороший ответ", good), ("плохой ответ", bad)]:
        v = judge_json(client, model, JUDGE_PROMPT.format(question=question, reference=reference, answer=answer))
        print(f"{name}: score={v.get('score')} — {v.get('reason')}")

    print("\n=== смещение позиции: пара в обоих порядках ===")
    v1 = judge_json(client, model, PAIR_PROMPT.format(question=question, a=good, b=bad))
    v2 = judge_json(client, model, PAIR_PROMPT.format(question=question, a=bad, b=good))
    print(f"хороший первым:  winner={v1.get('winner')} — {v1.get('reason')}")
    print(f"хороший вторым: winner={v2.get('winner')} — {v2.get('reason')}")
    consistent = (v1.get("winner") == 1) and (v2.get("winner") == 2)
    print(f"\nсудья согласован в обоих порядках: {consistent}")
    print(
        """
Вывод: слабый судья (7B) дрейфует — в проде: сильнее модель судьи,
пара — в обеих порядках, и требование совпадения verdict'ов.
Смещения: позиция, любвь к длинному, стиль самого судьи.""",
    )


if __name__ == "__main__":
    main()
