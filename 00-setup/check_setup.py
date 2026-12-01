"""Проверка окружения llm-playground: python, venv, пакеты, .env, Ollama, модели.

Запуск из корня репо:
    make check
"""

from __future__ import annotations

import importlib
import json
import shutil
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OLLAMA_URL = "http://localhost:11434"

results: list[bool] = []


def report(name: str, ok: bool, hint: str = "") -> None:
    results.append(ok)
    mark = "ok" if ok else "FAIL"
    print(f"[{mark:>4}] {name}")
    if hint and not ok:
        print(f"       -> {hint}")


def read_env_file() -> dict[str, str] | None:
    env_path = ROOT / ".env"
    if not env_path.exists():
        return None
    env: dict[str, str] = {}
    for line in env_path.read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, _, value = line.partition("=")
            env[key.strip()] = value.strip()
    return env


def model_installed(names: set[str], model: str) -> bool:
    if model in names:
        return True
    if ":" in model:
        return False
    return model in {name.split(":")[0] for name in names}


def finish() -> int:
    print()
    if results and all(results):
        print("Окружение готово: можно запускать 00-setup/01_curl_call.sh и 00-setup/02_python_call.py")
        return 0
    print("Окружение не готово: исправьте FAIL-пункты и запустите проверку повторно")
    return 1


def main() -> int:
    print(f"python {sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}")
    report("python >= 3.10", sys.version_info >= (3, 10), "brew install python@3.12")

    report("virtualenv (venv)", sys.prefix != sys.base_prefix, "make setup")

    for module in ("openai", "dotenv", "numpy"):
        try:
            importlib.import_module(module)
            ok = True
        except ImportError:
            ok = False
        report(f"пакет {module}", ok, "make setup")

    env = read_env_file()
    if env is None:
        report("файл .env", False, "cp .env.example .env")
        return finish()

    base_url = env.get("LLM_BASE_URL", "http://localhost:11434/v1")
    llm_model = env.get("LLM_MODEL", "qwen2.5:7b")
    embed_model = env.get("EMBED_MODEL", "nomic-embed-text")

    if not base_url.startswith("http://localhost"):
        print(f"[skip] проверки Ollama: LLM_BASE_URL = {base_url}")
        return finish()

    ollama_path = shutil.which("ollama")
    report("ollama установлен", ollama_path is not None, "brew install ollama")
    if ollama_path is None:
        return finish()

    try:
        with urllib.request.urlopen(f"{OLLAMA_URL}/api/tags", timeout=3) as response:
            payload = json.loads(response.read())
        models = payload.get("models", [])
        server_ok = True
    except (urllib.error.URLError, OSError):
        models = []
        server_ok = False
    report("ollama-сервер работает (localhost:11434)", server_ok, "ollama serve")

    if server_ok:
        names = {m.get("name") for m in models}
        for label, model in (("LLM_MODEL", llm_model), ("EMBED_MODEL", embed_model)):
            report(f"модель {label} = {model} установлена", model_installed(names, model), f"ollama pull {model}")

    return finish()


if __name__ == "__main__":
    sys.exit(main())
