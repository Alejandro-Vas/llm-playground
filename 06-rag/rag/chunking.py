"""Чанкование: режем документы на куски для эмбеддинга.

Две стратегии:
- chunk_text: фиксированные 500 символов с overlap 100 — просто,
  но режет слова и отбивает заголовки от текста;
- chunk_by_headings: по ##-заголовкам — семантически чище (задание модуля).
"""


def chunk_text(text: str, max_chars: int = 500, overlap: int = 100) -> list[str]:
    chunks: list[str] = []
    start = 0
    while start < len(text):
        end = min(start + max_chars, len(text))
        if end < len(text):  # не режем посреди слова
            space = text.rfind(" ", start, end)
            if space > start:
                end = space
        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)
        if end >= len(text):
            break
        start = max(end - overlap, start + 1)
    return chunks


def chunk_by_headings(text: str, max_chars: int = 600) -> list[str]:
    """Режем по ##-заголовкам; длинный секция — по абзацам, дальше — по max_chars."""
    sections: list[str] = []
    current: list[str] = []
    for line in text.splitlines():
        if line.startswith("## "):
            if current:
                sections.append("\n".join(current))
            current = [line]
        else:
            current.append(line)
    if current:
        sections.append("\n".join(current))

    chunks: list[str] = []
    for section in sections:
        section = section.strip()
        if not section:
            continue
        if len(section) <= max_chars:
            chunks.append(section)
            continue
        parts = [p for p in section.split("\n\n") if p.strip()]
        for part in parts:
            if len(part) <= max_chars:
                chunks.append(part)
            else:
                chunks.extend(chunk_text(part, max_chars=max_chars, overlap=100))
    return chunks
