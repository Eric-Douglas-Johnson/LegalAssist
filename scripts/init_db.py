"""Apply schema.sql to the configured database.

    python -m scripts.init_db

Requires the pgvector extension to be allowlisted on the Azure Postgres server
(Server parameters > azure.extensions > VECTOR).
"""
from __future__ import annotations

import asyncio
from pathlib import Path

import asyncpg

from app.config import get_settings

SCHEMA_PATH = Path(__file__).resolve().parent.parent / "schema.sql"


async def main() -> None:
    settings = get_settings()
    sql = SCHEMA_PATH.read_text(encoding="utf-8")
    conn = await asyncpg.connect(dsn=settings.dsn)
    try:
        await conn.execute(sql)
        print(f"Applied schema from {SCHEMA_PATH}")
    finally:
        await conn.close()


if __name__ == "__main__":
    asyncio.run(main())
