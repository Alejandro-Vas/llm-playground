"""Ближайшие соседи + PCA-визуализация (768 измерений → 2D).

Запуск из корня репо:
    .venv/bin/python 05-embeddings/03_nearest_neighbors.py
Результат: 05-embeddings/neighbors.png
"""

import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # без окна: картинка в файл
import matplotlib.pyplot as plt
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from common.llm import get_client, get_embed_model  # noqa: E402

DOCS = [
    "Курс по питону для абсолютно начинающих: с первого «привет, мир»",
    "Десять способов быстрее выучить программирование",
    "Справочник python: переменные, циклы, функции",
    "История питона как рептилии: откуда взялось имя языка",
    "Машинное обучение на питоне: обзор библиотек",
    "Как приготовить классический борщ",
    "Гид по выбору ноутбука для работы",
    "Биржевой рынок: базовый словарь новичка",
    "Поездка в Японию: маршрут на 7 дней",
    "Поиск работы для джун-разработчика: с чего начать",
]
QUERY = "как научиться питону"


def pca2d(vecs: np.ndarray) -> np.ndarray:
    """PCA в 8 строк: центрирование + SVD.
    (sklearn.PCA внутри делает то же самое — здесь избегаем зависимости.)"""
    x = vecs - vecs.mean(axis=0)
    _, _, vt = np.linalg.svd(x, full_matrices=False)
    return x @ vt[:2].T


def main() -> None:
    client = get_client()
    model = get_embed_model()
    r = client.embeddings.create(model=model, input=DOCS + [QUERY])
    vecs = np.array([d.embedding for d in r.data], dtype="float32")
    norms = np.linalg.norm(vecs, axis=1, keepdims=True)
    vecs = vecs / np.where(norms == 0, 1.0, norms)

    q = vecs[-1]
    doc_scores = [(float(q @ v), i) for i, v in enumerate(vecs[:-1])]

    print("=== top-3 соседа запроса ===")
    for score, i in sorted(doc_scores, reverse=True)[:3]:
        print(f"  {score:+.3f}  {DOCS[i][:60]}")

    # PCA: 768 → 2 измерения для картинки
    xy = pca2d(vecs)
    fig, ax = plt.subplots(figsize=(9, 6))
    for i, (x, y) in enumerate(xy[:-1]):
        ax.scatter(x, y, s=30, color="steelblue")
        ax.annotate(DOCS[i][:26], (x, y), fontsize=7)
    qx, qy = xy[-1]
    ax.scatter(qx, qy, s=140, marker="*", color="red", zorder=5)
    ax.annotate(QUERY, (qx, qy), fontsize=10, color="red")
    ax.set_title(f"PCA: {model} (768 → 2 измерения)")
    ax.axis("off")
    out = Path(__file__).parent / "neighbors.png"
    fig.savefig(out, dpi=120)
    print(f"\nкартинка: {out}")
    print(
        """Вывод: даже после сжатия 768 измерений до 2 «облако» близких
документов остаётся рядом с запросом — в 768 измерениях поиск опирается
именно на эту близость.""",
    )


if __name__ == "__main__":
    main()
