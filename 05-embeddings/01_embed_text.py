"""Текст → вектор: что такое эмбеддинг.

Запуск из корня репо:
    .venv/bin/python 05-embeddings/01_embed_text.py
"""

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from common.llm import get_client, get_embed_model  # noqa: E402


def cosine(a: np.ndarray, b: np.ndarray) -> float:
    return float(a @ b / (np.linalg.norm(a) * np.linalg.norm(b)))


def main() -> None:
    client = get_client()
    model = get_embed_model()

    texts = [
        "как научиться питону",
        "python для начинающих",
        "рецепт борща",
    ]
    r = client.embeddings.create(model=model, input=texts)
    vecs = {t: np.array(d.embedding, dtype="float32") for t, d in zip(texts, r.data)}

    print(f"model: {model}\n")
    for t in texts:
        v = vecs[t]
        print(f"{t!r}: {v.shape[0]} измерений, первые 8: {np.round(v[:8], 3)}")

    print("\nкосинус по парам (полные таблицы — файл 02):")
    for i in range(len(texts)):
        for j in range(i + 1, len(texts)):
            a, b = texts[i], texts[j]
            print(f"  {a!r} vs {b!r}: {cosine(vecs[a], vecs[b]):+.3f}")

    print(
        """
Вывод: вектор — «координаты смысла». Схожие тексты рядом (высокий cos),
несхожие — далеко. Дальше — математика (косинус) и применение (поиск).""",
    )


if __name__ == "__main__":
    main()
