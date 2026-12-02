"""Косинусная близость без библиотек + почему поиск по подстроке слеп.

Запуск из корня репо:
    .venv/bin/python 05-embeddings/02_similarity.py
"""

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from common.llm import get_client, get_embed_model  # noqa: E402

PHRASES = [
    "как научиться питону",
    "python для начинающих",
    "история питона как рептилии",
    "машинное обучение на питоне",
    "как приготовить борщ",
    "лучшие языки программирования",
    "поиск работы: разработчик",
    "биржевой рынок сегодня",
    "поездка в японию",
    "рецепт кофе",
]

QUERY = "как научиться питону"


def cosine(a: np.ndarray, b: np.ndarray) -> float:
    """cos = (a·b) / (|a|·|b|): 1 — одно направление, 0 — не связано, -1 — противоположно."""
    return float(a @ b / (np.linalg.norm(a) * np.linalg.norm(b)))


def embed_all(client, model: str, texts: list[str]) -> np.ndarray:
    r = client.embeddings.create(model=model, input=texts)
    vecs = np.array([d.embedding for d in r.data], dtype="float32")
    norms = np.linalg.norm(vecs, axis=1, keepdims=True)
    return vecs / np.where(norms == 0, 1.0, norms)  # нормализовали: cos = скалярное


def main() -> None:
    client = get_client()
    model = get_embed_model()
    vecs = embed_all(client, model, PHRASES)
    q = embed_all(client, model, [QUERY])[0]

    print(f"model: {model}\n")
    print("=== косинус: запрос vs все фразы ===")
    scores = [(cosine(q, v), t) for v, t in zip(vecs, PHRASES)]
    for score, t in sorted(scores, reverse=True):
        bar = "█" * int((score + 1) * 20)
        print(f"  {score:+.3f} {bar:<40} {t}")

    print("\n=== а что нашёл бы наивный поиск по подстроке ===")
    for needle in ("питону", "питон"):
        found = [t for t in PHRASES if needle in t]
        print(f"  поиск {needle!r}: {found if found else '— ничего'}")

    print(
        """
Вывод: подстрока «питону» не найдёт ни одного релевантного документа
(«питон» найдёт только рептилию — ложный друг), а косинус ставит
«python для начинающих» и «машинное обучение на питоне» наверх.
Сравнивается смысл, не строка.""",
    )


if __name__ == "__main__":
    main()
