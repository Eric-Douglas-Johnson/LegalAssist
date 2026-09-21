"""Retrieval-augmented generation: answer legal questions with citations."""
from __future__ import annotations

from .config import get_settings
from .embeddings import get_client
from .models import AskResponse, Citation
from .search import search

SYSTEM_PROMPT = (
    "You are LegalAssist, a careful legal research assistant. Answer the user's "
    "question using ONLY the numbered context passages provided. Cite every claim "
    "with the passage marker in square brackets, e.g. [1] or [2][3]. If the context "
    "does not contain the answer, say so plainly and do not speculate. Do not give "
    "legal advice; provide information grounded in the passages. Be concise and precise."
)


def _build_context(hits) -> str:
    blocks = []
    for i, h in enumerate(hits, start=1):
        label = h.title or h.source
        blocks.append(f"[{i}] ({label})\n{h.content}")
    return "\n\n".join(blocks)


async def answer_question(question: str, k: int | None = None) -> AskResponse:
    s = get_settings()
    hits = await search(question, k=k)

    if not hits:
        return AskResponse(
            answer=(
                "I couldn't find any relevant passages in the knowledge base for "
                "that question. Try ingesting more documents or rephrasing."
            ),
            citations=[],
        )

    context = _build_context(hits)
    user_prompt = (
        f"Question:\n{question}\n\n"
        f"Context passages:\n{context}\n\n"
        "Answer, citing passages by their [n] markers:"
    )

    resp = await get_client().chat.completions.create(
        model=s.chat_deployment,  # Azure: deployment name
        temperature=0.1,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ],
    )
    answer = resp.choices[0].message.content or ""

    citations = [
        Citation(
            marker=f"[{i}]",
            chunk_id=h.chunk_id,
            document_id=h.document_id,
            source=h.source,
            title=h.title,
            content=h.content,
            score=h.score,
        )
        for i, h in enumerate(hits, start=1)
    ]
    return AskResponse(answer=answer, citations=citations)
