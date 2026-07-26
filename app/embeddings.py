"""Azure OpenAI embeddings and chat clients."""
from __future__ import annotations

from openai import AsyncAzureOpenAI

from .config import get_settings

_client: AsyncAzureOpenAI | None = None


def get_client() -> AsyncAzureOpenAI:
    global _client
    if _client is None:
        s = get_settings()
        _client = AsyncAzureOpenAI(
            azure_endpoint=s.azure_openai_endpoint,
            api_key=s.azure_openai_api_key,
            api_version=s.azure_openai_api_version,
        )
    return _client


async def embed_texts(texts: list[str]) -> list[list[float]]:
    """Embed a batch of texts. Returns one vector per input, order preserved."""
    if not texts:
        return []
    s = get_settings()
    resp = await get_client().embeddings.create(
        model=s.embed_deployment,  # Azure: this is the *deployment* name
        input=texts,
    )
    # API returns items with an index; sort to be safe before stripping it.
    items = sorted(resp.data, key=lambda d: d.index)
    return [item.embedding for item in items]


async def embed_query(text: str) -> list[float]:
    (vec,) = await embed_texts([text])
    return vec
