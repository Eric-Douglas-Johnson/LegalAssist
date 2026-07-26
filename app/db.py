"""Async Postgres connection pool with pgvector registered per connection."""
from __future__ import annotations

import json

import asyncpg
from pgvector.asyncpg import register_vector

from .config import get_settings

_pool: asyncpg.Pool | None = None


async def _init_connection(conn: asyncpg.Connection) -> None:
    # pgvector must be registered on every connection so the driver can encode
    # Python lists as `vector` and decode them back.
    await register_vector(conn)
    # Decode JSONB to dicts (and encode dicts) instead of asyncpg's raw strings.
    await conn.set_type_codec(
        "jsonb",
        encoder=json.dumps,
        decoder=json.loads,
        schema="pg_catalog",
    )


async def get_pool() -> asyncpg.Pool:
    global _pool
    if _pool is None:
        settings = get_settings()
        _pool = await asyncpg.create_pool(
            dsn=settings.dsn,
            min_size=1,
            max_size=10,
            init=_init_connection,
            command_timeout=60,
        )
    return _pool


async def close_pool() -> None:
    global _pool
    if _pool is not None:
        await _pool.close()
        _pool = None
