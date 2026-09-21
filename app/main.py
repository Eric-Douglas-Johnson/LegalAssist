"""FastAPI application: ingest, search, RAG-chat endpoints, and the web UI."""
from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .db import close_pool, get_pool
from .ingest import extract_text, ingest_document
from .models import (
    AskRequest,
    AskResponse,
    DocumentListResponse,
    DocumentSummary,
    IngestResponse,
    IngestTextRequest,
    SearchRequest,
    SearchResponse,
)
from .rag import answer_question
from .search import search

STATIC_DIR = Path(__file__).parent / "static"

# Anything else we have no text extractor for.
ALLOWED_SUFFIXES = {".txt", ".md", ".pdf"}


@asynccontextmanager
async def lifespan(app: FastAPI):
    await get_pool()  # warm the pool at startup so first request isn't slow
    yield
    await close_pool()


app = FastAPI(
    title="LegalAssist",
    description="Semantic search + RAG over legal documents (Azure Postgres + pgvector).",
    version="0.1.0",
    lifespan=lifespan,
)

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/health")
async def health() -> dict:
    pool = await get_pool()
    async with pool.acquire() as conn:
        one = await conn.fetchval("SELECT 1")
    return {"status": "ok", "db": one == 1}


@app.post("/ingest", response_model=IngestResponse)
async def ingest(req: IngestTextRequest) -> IngestResponse:
    try:
        doc_id, n = await ingest_document(
            source=req.source,
            content=req.content,
            title=req.title,
            metadata=req.metadata,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return IngestResponse(document_id=doc_id, chunks_ingested=n)


@app.post("/ingest/file", response_model=IngestResponse)
async def ingest_file(
    file: UploadFile = File(...),
    title: str | None = Form(default=None),
) -> IngestResponse:
    """Upload a .txt/.md/.pdf and ingest it. Source is the filename."""
    filename = file.filename or "upload"
    suffix = Path(filename).suffix.lower()
    if suffix not in ALLOWED_SUFFIXES:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type {suffix or '(none)'}. "
            f"Allowed: {', '.join(sorted(ALLOWED_SUFFIXES))}.",
        )

    data = await file.read()
    if not data:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")

    try:
        text = extract_text(filename, data)
    except Exception as e:  # malformed PDF, bad encoding, ...
        raise HTTPException(status_code=400, detail=f"Could not read {filename}: {e}")

    try:
        doc_id, n = await ingest_document(
            source=filename,
            content=text,
            title=title or Path(filename).stem,
            metadata={"filename": filename, "upload": True},
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return IngestResponse(document_id=doc_id, chunks_ingested=n)


@app.get("/documents", response_model=DocumentListResponse)
async def list_documents() -> DocumentListResponse:
    pool = await get_pool()
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            """
            SELECT d.id, d.source, d.title, d.metadata, d.created_at,
                   COUNT(c.id) AS chunk_count
            FROM documents d
            LEFT JOIN chunks c ON c.document_id = d.id
            GROUP BY d.id
            ORDER BY d.created_at DESC
            """
        )
    return DocumentListResponse(
        documents=[
            DocumentSummary(
                id=r["id"],
                source=r["source"],
                title=r["title"],
                chunk_count=r["chunk_count"],
                created_at=r["created_at"],
                metadata=dict(r["metadata"]) if r["metadata"] else {},
            )
            for r in rows
        ]
    )


@app.delete("/documents/{document_id}")
async def delete_document(document_id: int) -> dict:
    pool = await get_pool()
    async with pool.acquire() as conn:
        # Chunks go with it via ON DELETE CASCADE.
        deleted = await conn.fetchval(
            "DELETE FROM documents WHERE id = $1 RETURNING id", document_id
        )
    if deleted is None:
        raise HTTPException(status_code=404, detail=f"No document with id {document_id}.")
    return {"deleted": deleted}


@app.post("/search", response_model=SearchResponse)
async def search_endpoint(req: SearchRequest) -> SearchResponse:
    hits = await search(req.query, k=req.k)
    return SearchResponse(hits=hits)


@app.post("/ask", response_model=AskResponse)
async def ask(req: AskRequest) -> AskResponse:
    return await answer_question(req.question, k=req.k)


@app.get("/", include_in_schema=False)
async def home() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")
