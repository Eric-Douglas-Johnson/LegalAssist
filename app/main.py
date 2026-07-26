"""FastAPI application exposing ingest, search, and RAG-chat endpoints."""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse

from .db import close_pool, get_pool
from .ingest import ingest_document
from .models import (
    AskRequest,
    AskResponse,
    IngestResponse,
    IngestTextRequest,
    SearchRequest,
    SearchResponse,
)
from .rag import answer_question
from .search import search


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


@app.post("/search", response_model=SearchResponse)
async def search_endpoint(req: SearchRequest) -> SearchResponse:
    hits = await search(req.query, k=req.k)
    return SearchResponse(hits=hits)


@app.post("/ask", response_model=AskResponse)
async def ask(req: AskRequest) -> AskResponse:
    return await answer_question(req.question, k=req.k)


@app.get("/", response_class=HTMLResponse)
async def home() -> str:
    return _INDEX_HTML


_INDEX_HTML = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>LegalAssist</title>
  <style>
    :root { color-scheme: light dark; }
    body { font-family: system-ui, sans-serif; max-width: 780px; margin: 2rem auto; padding: 0 1rem; }
    h1 { margin-bottom: .25rem; }
    p.sub { color: #888; margin-top: 0; }
    textarea { width: 100%; min-height: 80px; font: inherit; padding: .6rem; box-sizing: border-box; }
    button { font: inherit; padding: .5rem 1rem; cursor: pointer; margin-top: .5rem; }
    #answer { white-space: pre-wrap; margin-top: 1.5rem; padding: 1rem; border: 1px solid #8884; border-radius: 8px; }
    .cite { font-size: .85rem; color: #888; margin-top: 1rem; }
    .cite li { margin: .2rem 0; }
  </style>
</head>
<body>
  <h1>LegalAssist</h1>
  <p class="sub">Ask a question. Answers are grounded in your ingested legal documents.</p>
  <textarea id="q" placeholder="e.g. What are the termination clauses in the master services agreement?"></textarea>
  <div><button onclick="ask()">Ask</button></div>
  <div id="answer" hidden></div>
  <ol id="cites" class="cite"></ol>
  <script>
    async function ask() {
      const q = document.getElementById('q').value.trim();
      if (!q) return;
      const ansEl = document.getElementById('answer');
      const citesEl = document.getElementById('cites');
      ansEl.hidden = false; ansEl.textContent = 'Thinking…'; citesEl.innerHTML = '';
      try {
        const r = await fetch('/ask', {
          method: 'POST', headers: {'Content-Type': 'application/json'},
          body: JSON.stringify({ question: q })
        });
        const data = await r.json();
        ansEl.textContent = data.answer || '(no answer)';
        for (const c of (data.citations || [])) {
          const li = document.createElement('li');
          li.textContent = `${c.marker} ${c.title || c.source} (score ${c.score.toFixed(3)})`;
          citesEl.appendChild(li);
        }
      } catch (e) {
        ansEl.textContent = 'Error: ' + e;
      }
    }
  </script>
</body>
</html>"""
