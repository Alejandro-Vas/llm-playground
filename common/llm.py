"""Фабрика LLM-клиента: источник и модель берутся из .env."""

from __future__ import annotations

import os

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

_client: OpenAI | None = None


def get_client() -> OpenAI:
    global _client
    if _client is None:
        _client = OpenAI(
            base_url=os.environ.get("LLM_BASE_URL", "http://localhost:11434/v1"),
            api_key=os.environ.get("LLM_API_KEY", "ollama"),
        )
    return _client


def get_model() -> str:
    return os.environ.get("LLM_MODEL", "qwen2.5:7b")


def get_embed_model() -> str:
    return os.environ.get("EMBED_MODEL", "nomic-embed-text")
