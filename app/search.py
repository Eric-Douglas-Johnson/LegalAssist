"""Vector similarity search over chunks."""
from __future__ import annotations

from .config import get_settings
from .db import get_pool
from .embeddings import embed_query
from .models import SearchHit


async def search(query: str, k: int | None = None) -> list[SearchHit]:
    """Embed the query and return the k nearest chunks by cosine similarity."""
    s = get_settings()
    k = k or s.top_k
    query_vec = await embed_query(query)

    pool = await get_pool()
    async with pool.acquire() as conn:
        # `<=>` is pgvector cosine distance (0 = identical). Similarity = 1 - dist.
        rows = await conn.fetch(
            """
            SELECT
                c.id            AS chunk_id,
                c.document_id   AS document_id,
                d.source        AS source,
                d.title         AS title,
                c.content       AS content,
                c.metadata      AS metadata,
                1 - (c.embedding <=> $1) AS score
            FROM chunks c
            JOIN documents d ON d.id = c.document_id
            ORDER BY c.embedding <=> $1
            LIMIT $2
            """,
            query_vec,
            k,
        )

    return [
        SearchHit(
            chunk_id=r["chunk_id"],
            document_id=r["document_id"],
            source=r["source"],
            title=r["title"],
            content=r["content"],
            score=float(r["score"]),
            metadata=dict(r["metadata"]) if r["metadata"] else {},
        )
        for r in rows
    ]
