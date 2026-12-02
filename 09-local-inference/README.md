# Модуль 09 — Локальный инференс: GGUF, квантование, vLLM

Независимый модуль (не зависит от 01-08).

## Теория (кратко)

- **GGUF** — однофайловый контейнер модели (веса + токенизатор + метаданные);
  родной формат Ollama/llama.cpp.
- **Квантование** (Q4/Q8): меньше бит на вес → меньше RAM, потеря качества
  ~1-2%. «7B — это 4 GB, а не 14» — это Q4_K_M.
- **vLLM** — движок сервинга: continuous batching + paged attention.
  Имя твоего провайдера в OpenCode — это движок, не модель.

Развёрнуто: `02_gguf.md`, `03_vllm.md`.

## Файлы

| Файл | Что это |
| --- | --- |
| `01_models_benchmark.py` | скорость + качество на фиксированном тесте (только установленные модели) |
| `02_gguf.md` | GGUF и квантование: precision vs RAM |
| `03_vllm.md` | vLLM: continuous batching, paged attention |

## Запуск

```bash
ollama pull qwen2.5:1b   # для сравнения (опционально)
.venv/bin/python 09-local-inference/01_models_benchmark.py
```
