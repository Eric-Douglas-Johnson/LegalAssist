# LegalAssist

Semantic search and **retrieval-augmented Q&A over legal documents**, backed by
**Azure Database for PostgreSQL** with **pgvector** and **Azure OpenAI** embeddings.

Ask a legal question → the app embeds it, finds the closest passages in your
document store via vector search, and has an LLM answer using *only* those
passages, with inline citations.

```
question ──▶ embed (Azure OpenAI) ──▶ pgvector KNN ──▶ top-k passages ──▶ LLM ──▶ answer + [citations]
```

## Stack

| Piece        | Choice |
|--------------|--------|
| API          | FastAPI (async) |
| Database     | Azure Database for PostgreSQL Flexible Server + `pgvector` |
| Driver       | `asyncpg` with the `pgvector` codec |
| Embeddings   | Azure OpenAI `text-embedding-3-small` (1536-dim) |
| Generation   | Azure OpenAI `gpt-4o-mini` |

## Project layout

```
app/
  config.py      # env-driven settings (Pydantic)
  db.py          # asyncpg pool; registers pgvector + JSONB codecs
  embeddings.py  # Azure OpenAI embed + chat clients
  chunking.py    # token-aware document chunking (tiktoken)
  ingest.py      # chunk → embed → store; also a CLI
  search.py      # cosine KNN over chunks
  rag.py         # retrieve + grounded LLM answer with citations
  models.py      # request/response schemas
  main.py        # FastAPI app: /ask /search /ingest /documents /health + UI
  static/        # the web UI (plain HTML/CSS/JS, no build step)
schema.sql       # tables, HNSW vector index, FTS index
scripts/init_db.py  # apply schema.sql
data/            # put your .txt/.md/.pdf documents here
```

## 1. Provision Azure resources

**Azure Database for PostgreSQL — Flexible Server**
1. Create a Flexible Server (Postgres 15+).
2. Enable pgvector: **Server parameters → `azure.extensions` → add `VECTOR` → Save.**
   (Azure requires extensions to be allowlisted before `CREATE EXTENSION` works.)
3. Under **Networking**, add your IP to the firewall (or use a private endpoint).
4. Create a database named `legalassist`.

**Azure OpenAI**
1. Create an Azure OpenAI resource.
2. In Azure OpenAI Studio, **deploy** two models and note the *deployment names*:
   - an embedding model, e.g. `text-embedding-3-small`
   - a chat model, e.g. `gpt-4o-mini`

## 2. Configure

```bash
cp .env.example .env
# then fill in PGHOST/PGPASSWORD and AZURE_OPENAI_* values
```

> If you switch the embedding model, update **both** `EMBED_DIM` in `.env` and the
> `vector(N)` dimension in `schema.sql` (small = 1536, large = 3072).

## 3. Install & initialise

```bash
py -m venv .venv
.venv\Scripts\activate        # Windows PowerShell
# source .venv/bin/activate   # macOS/Linux

pip install -r requirements.txt

# Create the tables and indexes:
py -m scripts.init_db
```

## 4. Ingest documents

```bash
# CLI: files from disk (.txt, .md, .pdf)
py -m app.ingest data/sample_contract.txt
py -m app.ingest data/*.pdf --title "Case law bundle"
```

Or via the API once the server is running (see below): `POST /ingest`.

## 5. Run

```bash
uvicorn app.main:app --reload
```

- Web UI:            http://localhost:8000/
- Interactive docs:  http://localhost:8000/docs
- Health check:      http://localhost:8000/health

### Endpoints

```bash
# Retrieval-augmented answer with citations
curl -s http://localhost:8000/ask -H "Content-Type: application/json" \
  -d '{"question": "How much notice is required to terminate for convenience?"}'

# Raw vector search
curl -s http://localhost:8000/search -H "Content-Type: application/json" \
  -d '{"query": "confidentiality survival period", "k": 5}'

# Ingest text directly
curl -s http://localhost:8000/ingest -H "Content-Type: application/json" \
  -d '{"source": "memo-1", "title": "Client memo", "content": "..."}'

# Upload a file (.txt, .md, .pdf)
curl -s http://localhost:8000/ingest/file -F "file=@data/sample_contract.txt"

# List / delete ingested documents
curl -s http://localhost:8000/documents
curl -s -X DELETE http://localhost:8000/documents/1
```

### Web UI

`http://localhost:8000/` serves a three-tab interface:

- **Ask** - question in, grounded answer out; the `[n]` markers in the answer are
  clickable and jump to the source passage they came from.
- **Search** - raw vector search, showing each passage with its similarity score.
- **Library** - drag-and-drop upload (or paste text), plus the list of ingested
  documents with chunk counts and a delete action.

## Notes & next steps

- **Cosine similarity** is used (`<=>` operator); scores are `1 - distance`, higher = closer.
- The HNSW index is created in `schema.sql`. For very large bulk loads, ingest first
  then rebuild the index for faster loading.
- `schema.sql` also creates a full-text index — a starting point for **hybrid search**
  (combine `to_tsvector` keyword matching with vector similarity).
- **This is an information-retrieval tool, not legal advice.** The system prompt
  instructs the model to answer only from retrieved passages and to decline when the
  answer isn't present.
- Deploying to Azure: containerize with a `Dockerfile` and run on Azure Container Apps
  or App Service; use **Managed Identity** for Azure OpenAI and Postgres instead of
  keys in production. See `docs/DEPLOY.md`.
