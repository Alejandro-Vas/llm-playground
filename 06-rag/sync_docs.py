"""Копирует README репо в data/repo_docs/ — dogfooding-корпус отдельно от основного.

Основной корпус поиска (data/docs/) — учебные авто-доки, чтобы RAG искал
по ним. README репо лежат рядом, но в индекс не попадают.

Запуск из корня репо:
    .venv/bin/python 06-rag/sync_docs.py
"""

import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEST = ROOT / "06-rag" / "data" / "repo_docs"

# (источник, имя в corpus) — имена без цифр, чтобы было понятно, откуда чанк
SOURCES = [
    (ROOT / "README.md", "root-README.md"),
    (ROOT / "00-setup" / "README.md", "00-setup-README.md"),
    (ROOT / "01-llm-basics" / "README.md", "01-llm-basics-README.md"),
]


def main() -> None:
    DEST.mkdir(parents=True, exist_ok=True)
    for src, name in SOURCES:
        if src.exists():
            shutil.copy(src, DEST / name)
            print(f"  {src.relative_to(ROOT)} → {name}")
        else:
            print(f"  (нет) {src.relative_to(ROOT)}")
    print("готово. Дальше: .venv/bin/python 06-rag/demo.py \"твой вопрос\"")


if __name__ == "__main__":
    main()
