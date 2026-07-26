"""Token-aware text chunking for legal documents."""
from __future__ import annotations

import re

import tiktoken

from .config import get_settings

# text-embedding-3-* and gpt-4o* all use the o200k/cl100k family; cl100k_base
# is a safe tokenizer for length estimation regardless of exact model.
_enc = tiktoken.get_encoding("cl100k_base")


def _normalize(text: str) -> str:
    # Collapse runs of whitespace but keep paragraph breaks, which carry
    # structure in legal text (sections, clauses).
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def chunk_text(
    text: str,
    chunk_tokens: int | None = None,
    overlap: int | None = None,
) -> list[str]:
    """Split text into overlapping token windows.

    Overlap preserves context across chunk boundaries so a clause split in two
    is still retrievable from either side.
    """
    s = get_settings()
    chunk_tokens = chunk_tokens or s.chunk_tokens
    overlap = overlap if overlap is not None else s.chunk_overlap
    if overlap >= chunk_tokens:
        raise ValueError("overlap must be smaller than chunk_tokens")

    text = _normalize(text)
    if not text:
        return []

    tokens = _enc.encode(text)
    step = chunk_tokens - overlap
    chunks: list[str] = []
    for start in range(0, len(tokens), step):
        window = tokens[start : start + chunk_tokens]
        if not window:
            break
        chunk = _enc.decode(window).strip()
        if chunk:
            chunks.append(chunk)
        if start + chunk_tokens >= len(tokens):
            break
    return chunks
