-- LegalAssist database schema (Azure Database for PostgreSQL Flexible Server).
--
-- Before this runs, pgvector must be allowlisted on the server:
--   Azure portal > your Postgres server > Server parameters >
--   azure.extensions > add "VECTOR", then Save.
-- The CREATE EXTENSION below then succeeds.

CREATE EXTENSION IF NOT EXISTS vector;

-- One row per ingested source document (a statute, opinion, contract, etc.).
CREATE TABLE IF NOT EXISTS documents (
    id          BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    source      TEXT NOT NULL,             -- file path / URL / identifier
    title       TEXT,
    metadata    JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Chunks are the retrieval unit: a slice of a document plus its embedding.
CREATE TABLE IF NOT EXISTS chunks (
    id           BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    document_id  BIGINT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    chunk_index  INT NOT NULL,
    content      TEXT NOT NULL,
    -- NOTE: keep this dimension in sync with EMBED_DIM in your .env.
    -- text-embedding-3-small = 1536, text-embedding-3-large = 3072.
    embedding    vector(1536),
    metadata     JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (document_id, chunk_index)
);

-- Approximate nearest-neighbour index for cosine distance search.
-- HNSW gives good recall/latency; build it after bulk loads for speed.
CREATE INDEX IF NOT EXISTS chunks_embedding_hnsw_idx
    ON chunks USING hnsw (embedding vector_cosine_ops);

CREATE INDEX IF NOT EXISTS chunks_document_id_idx ON chunks (document_id);

-- Optional keyword search alongside vector search (hybrid retrieval).
CREATE INDEX IF NOT EXISTS chunks_content_fts_idx
    ON chunks USING gin (to_tsvector('english', content));
