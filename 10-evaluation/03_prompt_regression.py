"""Регрессионный сют модуля 03: 5 промпт-тестов, PASS/FAIL.

Запуск из корня репо:
    .venv/bin/python 10-evaluation/03_prompt_regression.py

Идея: промпт поменяли (ты, коллега, новая модель) — сют показывает,
какое поведение сломалось. Запущить после каждого изменения
промптов из 03-structured-output.
"""

import json
import sys
from pathlib import Path

from pydantic import BaseModel, Field

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from common.llm import get_client, get_model  # noqa: E402

# Промпт «копируется» из модуля 03 намеренно: папка с цифрой в имени
# не импортируется как пакет. Меняешь промпт — меняешь в двух местах.

REVIEW = "Смотрел «Дюну: Часть вторая». Шедевр, 9/10, советую."
JSON_PROMPT = (
    "Разбери отзыв в JSON: {title: str, rating: int от 1 до 10, "
    "genres: [str], verdict: recommend|meh|avoid}.\nОтзыв: " + REVIEW
)
WEATHER_TOOL = {
    "type": "function",
    "function": {
        "name": "get_weather",
        "description": "Погода в городе",
        "parameters": {
            "type": "object",
            "properties": {"city": {"type": "string"}},
            "required": ["city"],
        },
    },
}


class MovieReview(BaseModel):
    title: str
    rating: int = Field(ge=1, le=10)
    genres: list[str]
    verdict: str


passed, failed = 0, 0


def check(name: str, fn) -> None:
    global passed, failed
    try:
        fn()
        print(f"  PASS  {name}")
        passed += 1
    except AssertionError as e:
        print(f"  FAIL  {name}: {e}")
        failed += 1


def main() -> None:
    client = get_client()
    model = get_model()
    print(f"регрессионный сют модуля 03 ({model})\n")

    def json_response() -> str:
        r = client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": JSON_PROMPT}],
            response_format={"type": "json_object"},
            max_tokens=150,
        )
        return r.choices[0].message.content or ""

    # 1) JSON mode: ответ — валидный JSON
    def t1():
        json.loads(json_response())
    check("json mode: ответ — валидный JSON", t1)

    # 2) Pydantic: ответ парсится в MovieReview
    review_obj = None

    def t2():
        nonlocal review_obj
        review_obj = MovieReview.model_validate_json(json_response())
        assert review_obj.title
    check("pydantic: ответ парсится в MovieReview", t2)

    # 3) rating в диапазоне 1..10
    def t3():
        assert review_obj is not None, "тест 2 не прошёл — нет объекта"
        assert 1 <= review_obj.rating <= 10, f"rating={review_obj.rating} вне 1..10"
    check("rating в диапазоне 1..10", t3)

    # 4) function calling: модель возвращает вызов get_weather
    def t4():
        r = client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": "Какая погода в Париже?"}],
            tools=[WEATHER_TOOL],
            max_tokens=200,
        )
        calls = r.choices[0].message.tool_calls
        assert calls, "model не вернула tool_calls (finish_reason=" + str(r.choices[0].finish_reason) + ")"
        assert calls[0].function.name == "get_weather", f"назвали {calls[0].function.name!r}"
    check("function calling: возвращён вызов get_weather", t4)

    # 5) аргументы tool call — валидный JSON с полем city
    def t5():
        r = client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": "Какая погода в Париже?"}],
            tools=[WEATHER_TOOL],
            max_tokens=200,
        )
        calls = r.choices[0].message.tool_calls
        assert calls, "нет tool_calls"
        args = json.loads(calls[0].function.arguments)
        assert "city" in args, f"нет поля city: {args}"
    check("function calling: аргументы — JSON с 'city'", t5)

    print(f"\nрезультат: {passed} passed, {failed} failed")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
