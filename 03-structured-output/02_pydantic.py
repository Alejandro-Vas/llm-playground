"""Pydantic как контракт: парсим отзыв + «модель соврала».

Запуск из корня репо:
    .venv/bin/python 03-structured-output/02_pydantic.py
"""

import sys
from pathlib import Path

from pydantic import BaseModel, Field, ValidationError

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from common.llm import get_client, get_model  # noqa: E402


class MovieReview(BaseModel):
    """Контракт: JSON модели обязан выглядеть ровно так."""

    title: str
    rating: int = Field(ge=1, le=10)
    genres: list[str]
    verdict: str  # recommend | meh | avoid


SCHEMA = (
    "Верни JSON: {\"title\": str, \"rating\": int от 1 до 10, "
    "\"genres\": [str, ...], \"verdict\": recommend|meh|avoid}."
)


def parse_review(client, model: str, review: str) -> MovieReview | None:
    prompt = f"Разбери отзыв. {SCHEMA}\n\nОтзыв: {review}"
    r = client.chat.completions.create(
        model=model,
        messages=[{"role": "user", "content": prompt}],
        max_tokens=200,
        response_format={"type": "json_object"},
    )
    raw = r.choices[0].message.content or ""
    try:
        return MovieReview.model_validate_json(raw)
    except ValidationError as e:
        err = e.errors()[0]
        print(f"  модель «соврала»: поле {err['loc']} — {err['msg']}")
        print(f"  (сырой JSON: {raw[:120]}...)")
        return None


def main() -> None:
    client = get_client()
    model = get_model()

    reviews = [
        "Смотрел «Дюну: Часть вторая». Космическая опера, 9/10, шедевр, советую.",
        "Триллер был так себе: предсказуемый сюжет, 5/10, проходиться мимо.",
    ]
    print(f"model: {model}\n")
    for review in reviews:
        print(f"отзыв: {review[:60]}...")
        parsed = parse_review(client, model, review)
        if parsed:
            print(
                f"  ✓ MovieReview(title={parsed.title!r}, rating={parsed.rating}, "
                f"genres={parsed.genres}, verdict={parsed.verdict!r})\n"
            )
        else:
            print("  → что делать: ретраить с ошибкой в промпте или дефолт (см. ниже)\n")

    # Детерминированный демо: «модель соврала» — валидатор ловит без модели
    print("=== «модель соврала» на трёх строках (модель не нужна) ===")
    lying = {"title": "Бегущий по лезвию", "rating": 12, "genres": ["sci-fi"], "verdict": "recommend"}
    try:
        MovieReview.model_validate(lying)
    except ValidationError as e:
        print(f"  rating=12 пойман: {e.errors()[0]['msg']}")
    print(
        """
В проде: ValidationError → вернуть модели точную ошибку и попросить исправить
(ретрай-цикл, 1-2 итерации хватает), либо дефолтное безопасное значение.""",
    )


if __name__ == "__main__":
    main()
