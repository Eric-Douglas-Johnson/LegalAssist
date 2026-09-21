"""Ingestion: chunk a document, embed the chunks, and store them.

Usable both from the API and as a CLI:

    python -m app.ingest ./data/contract.pdf --title "Master Services Agreement"
    python -m app.ingest ./data/*.txt
"""
from __future__ import annotations

import argparse
import asyncio
import io
from pathlib import Path

from .chunking import chunk_text
from .db import close_pool, get_pool
from .embeddings import embed_texts


async def ingest_document(
    source: str,
    content: str,
    title: str | None = None,
    metadata: dict | None = None,
) -> tuple[int, int]:
    """Ingest raw text. Returns (document_id, num_chunks). Idempotent per source:
    re-ingesting the same source replaces its previous chunks."""
    metadata = metadata or {}
    chunks = chunk_text(content)
    if not chunks:
        raise ValueError(f"No text to ingest from source={source!r}")

    embeddings = await embed_texts(chunks)

    pool = await get_pool()
    async with pool.acquire() as conn:
        async with conn.transaction():
            # Replace any prior version of this source.
            await conn.execute("DELETE FROM documents WHERE source = $1", source)
            document_id: int = await conn.fetchval(
                """
                INSERT INTO documents (source, title, metadata)
                VALUES ($1, $2, $3)
                RETURNING id
                """,
                source,
                title,
                metadata,
            )
            await conn.executemany(
                """
                INSERT INTO chunks (document_id, chunk_index, content, embedding, metadata)
                VALUES ($1, $2, $3, $4, $5)
                """,
                [
                    (document_id, i, chunk, emb, {"chunk_index": i})
                    for i, (chunk, emb) in enumerate(zip(chunks, embeddings))
                ],
            )
    return document_id, len(chunks)


def extract_text(filename: str, data: bytes) -> str:
    """Extract text from raw file bytes, dispatching on extension.

    Shared by the CLI (which reads from disk) and the upload endpoint (which
    only ever has the bytes).
    """
    if Path(filename).suffix.lower() == ".pdf":
        from pypdf import PdfReader

        reader = PdfReader(io.BytesIO(data))
        return "\n\n".join(page.extract_text() or "" for page in reader.pages)
    return data.decode("utf-8", errors="replace")


def read_file(path: Path) -> str:
    """Read text from a .txt/.md file or extract text from a .pdf."""
    return extract_text(path.name, path.read_bytes())


async def _ingest_paths(paths: list[Path], title: str | None) -> None:
    try:
        for path in paths:
            if not path.exists():
                print(f"skip (not found): {path}")
                continue
            text = read_file(path)
            doc_id, n = await ingest_document(
                source=str(path),
                content=text,
                title=title or path.stem,
                metadata={"filename": path.name},
            )
            print(f"ingested {path} -> document_id={doc_id}, chunks={n}")
    finally:
        await close_pool()


def main() -> None:
    parser = argparse.ArgumentParser(description="Ingest legal documents into LegalAssist.")
    parser.add_argument("paths", nargs="+", help="Files to ingest (.txt, .md, .pdf).")
    parser.add_argument("--title", default=None, help="Override title for all files.")
    args = parser.parse_args()
    paths = [Path(p) for p in args.paths]
    asyncio.run(_ingest_paths(paths, args.title))


if __name__ == "__main__":
    main()
