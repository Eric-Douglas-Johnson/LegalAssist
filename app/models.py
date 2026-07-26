"""Pydantic request/response models for the API."""
from __future__ import annotations

from pydantic import BaseModel, Field


class IngestTextRequest(BaseModel):
    source: str = Field(..., description="Identifier for the document (path/URL/id).")
    title: str | None = None
    content: str = Field(..., min_length=1)
    metadata: dict = Field(default_factory=dict)


class IngestResponse(BaseModel):
    document_id: int
    chunks_ingested: int


class SearchRequest(BaseModel):
    query: str = Field(..., min_length=1)
    k: int | None = Field(default=None, ge=1, le=50)


class SearchHit(BaseModel):
    chunk_id: int
    document_id: int
    source: str
    title: str | None
    content: str
    score: float = Field(..., description="Cosine similarity in [0, 1]; higher is closer.")
    metadata: dict


class SearchResponse(BaseModel):
    hits: list[SearchHit]


class AskRequest(BaseModel):
    question: str = Field(..., min_length=1)
    k: int | None = Field(default=None, ge=1, le=50)


class Citation(BaseModel):
    marker: str = Field(..., description="Inline marker used in the answer, e.g. [1].")
    chunk_id: int
    document_id: int
    source: str
    title: str | None
    score: float


class AskResponse(BaseModel):
    answer: str
    citations: list[Citation]
