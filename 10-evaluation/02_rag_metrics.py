"""Метрики RAG: context recall + faithfulness + answer relevancy.

Гоняем пайплайн (модуль 06) по evals/questions.json (10 вопросов).

Запуск из корня репо:
    .venv/bin/python 10-evaluation/02_rag_metrics.py
(~10 вопросов × 2 вызова судьи + 10 генераций ≈ 2-4 мин локально)
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "06-rag"))  # пакет rag живёт в 06-rag/

from common.llm import get_client, get_model  # noqa: E402
from rag.generator import generate  # noqa: E402
from rag.pipeline import build  # noqa: E402
from rag.retriever import Retriever  # noqa: E402

EVALS = Path(__file__).resolve().parent / "evals" / "questions.json"

FAITH_PROMPT = """Ответ вытекает из контекста (без выдуманных фактов)?
Верни JSON: {{"ok": true|false, "reason": "<одна фраза>"}}
Контекст: {context}
Ответ: {answer}"""

RELEV_PROMPT = """Насколько ответ совпадает с эталоном по смыслу (1-5)?
Верни JSON: {{"score": <1-5>, "reason": "<одна фраза>"}}
Эталон: {reference}
Ответ: {answer}"""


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
        return {"ok": None, "score": None}


def main() -> None:
    client = get_client()
    model = get_model()
    questions = json.loads(EVALS.read_text(encoding="utf-8"))
    store = build()
    retriever = Retriever(store, store.texts)

    print(f"модель: {model}, вопросов: {len(questions)}\n")
    print(f"{'#':<3} {'recall':>6} {'faith':>6} {'relev':>5}  вопрос")
    print("-" * 90)

    recall_sum, faith_ok, relev_sum = 0.0, 0, 0.0
    for q in questions:
        contexts = retriever.retrieve(q["question"], top_k=3)
        context_text = "\n\n".join(c["text"] for c in contexts)
        answer = generate(q["question"], contexts)

        # context recall: keywords эталона нашлись в контексте (дешёвая, без LLM)
        hits = sum(1 for k in q["keywords"] if k.lower() in context_text.lower())
        recall = hits / len(q["keywords"])
        recall_sum += recall

        faith = judge_json(client, model, FAITH_PROMPT.format(context=context_text[:1500], answer=answer[:400]))
        relev = judge_json(client, model, RELEV_PROMPT.format(reference=q["answer"], answer=answer[:400]))
        faith_ok += 1 if faith.get("ok") else 0
        relev_sum += float(relev.get("score") or 0)

        print(
            f"{q['id']:<3} {recall:>5.0%} {'✓' if faith.get('ok') else '✗':>6} "
            f"{str(relev.get('score')):>5}  {q['question'][:44]}"
        )

    n = len(questions)
    print("-" * 90)
    print(f"итог: context recall {recall_sum / n:.0%}, faithfulness {faith_ok}/{n}, relevancy {relev_sum / n:.1f}/5")
    print(
        """
Чтение: recall низкий — ретривал (чанки/эмбеддинги/hybrid),
faith✗ — генератор (слабее «только по контексту»), relevancy — сам ответ.
Лечится по-разному: A/B из модуля 06, промпт генератора, сют из файла 03.""",
    )


if __name__ == "__main__":
    main()
