"""«Просто попроси JSON» vs JSON mode.

Запуск из корня репо:
    .venv/bin/python 03-structured-output/01_json_mode.py
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from common.llm import get_client, get_model  # noqa: E402

REVIEW = (
    "Смотрел «Дюну: Часть вторая». Шедевр, 9/10. "
    "Антагонист — это, ну, главная героиня. Камеры — топ."
)
PROMPT = (
    "Разбери отзыв в JSON с полями: title (str), rating (int, 0-10), mood (str).\n"
    f"Отзыв: {REVIEW}"
)


def try_parse(label: str, text: str) -> None:
    print(f"--- {label} ---")
    print(text.strip()[:200])
    try:
        data = json.loads(text)
        print(f"✓ json.loads: {data}\n")
    except json.JSONDecodeError as e:
        print(f"✗ json.loads упал: {e.msg} (позиция {e.pos})\n")


def main() -> None:
    client = get_client()
    model = get_model()

    # 1) просто попросили
    r1 = client.chat.completions.create(
        model=model, messages=[{"role": "user", "content": PROMPT}], max_tokens=150
    )
    try_parse("попросили JSON (без режима)", r1.choices[0].message.content or "")

    # 2) JSON mode: гарантия валидности, не форма
    r2 = client.chat.completions.create(
        model=model,
        messages=[{"role": "user", "content": PROMPT}],
        max_tokens=150,
        response_format={"type": "json_object"},
    )
    try_parse("JSON mode (response_format)", r2.choices[0].message.content or "")

    print(
        """Вывод: JSON mode закрывает «синтаксис» (валидный JSON),
но не «семантику» (мои поля) — для неё нужен Pydantic (файл 02).""",
    )


if __name__ == "__main__":
    main()
