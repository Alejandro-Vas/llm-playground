"""RAG-демо: вопрос → retrieve → ответ с источниками.

Запуск из корня репо:
    .venv/bin/python 06-rag/demo.py "слабые места BMW"
    .venv/bin/python 06-rag/demo.py "слабые места BMW" --hybrid
    .venv/bin/python 06-rag/demo.py --repl
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from rag.generator import generate  # noqa: E402
from rag.pipeline import build  # noqa: E402
from rag.retriever import Retriever  # noqa: E402


def ask(query: str, hybrid: bool = False, top_k: int = 3) -> None:
    store = build()
    retriever = Retriever(store, store.texts)
    contexts = retriever.retrieve(query, top_k=top_k, hybrid=hybrid)

    print("=== найдено ===")
    for c in contexts:
        first = c["text"][:70].replace("\n", " ")
        print(f"  [{c['score']:+.3f}] ({c['source']}) {first}...")

    print("\n=== ответ ===")
    print(generate(query, contexts))
    print()


def main() -> None:
    parser = argparse.ArgumentParser(description="RAG по докам llm-playground")
    parser.add_argument("query", nargs="?", help="вопрос")
    parser.add_argument("--repl", action="store_true", help="интерактивный режим")
    parser.add_argument("--hybrid", action="store_true", help="vectors + BM25 (A/B)")
    parser.add_argument("--top-k", type=int, default=3)
    args = parser.parse_args()

    if args.repl:
        print("RAG-режим (Ctrl-D — выход). Попробуй: «что за модуль 09»")
        while True:
            try:
                q = input("вопрос> ").strip()
            except EOFError:
                break
            if q:
                ask(q, hybrid=args.hybrid, top_k=args.top_k)
    elif args.query:
        ask(args.query, hybrid=args.hybrid, top_k=args.top_k)
    else:
        parser.print_help()
        sys.exit(1)


if __name__ == "__main__":
    main()
