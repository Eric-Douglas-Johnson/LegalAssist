"""Application settings, loaded from environment / .env."""
from __future__ import annotations

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # --- Postgres ---
    database_url: str | None = Field(default=None, alias="DATABASE_URL")
    pghost: str = Field(default="localhost", alias="PGHOST")
    pgport: int = Field(default=5432, alias="PGPORT")
    pgdatabase: str = Field(default="legalassist", alias="PGDATABASE")
    pguser: str = Field(default="postgres", alias="PGUSER")
    pgpassword: str = Field(default="", alias="PGPASSWORD")

    # --- Azure OpenAI ---
    azure_openai_endpoint: str = Field(default="", alias="AZURE_OPENAI_ENDPOINT")
    azure_openai_api_key: str = Field(default="", alias="AZURE_OPENAI_API_KEY")
    azure_openai_api_version: str = Field(
        default="2024-10-21", alias="AZURE_OPENAI_API_VERSION"
    )
    embed_deployment: str = Field(
        default="text-embedding-3-small", alias="EMBED_DEPLOYMENT"
    )
    chat_deployment: str = Field(default="gpt-4o-mini", alias="CHAT_DEPLOYMENT")
    embed_dim: int = Field(default=1536, alias="EMBED_DIM")

    # --- Retrieval / chunking ---
    chunk_tokens: int = Field(default=512, alias="CHUNK_TOKENS")
    chunk_overlap: int = Field(default=64, alias="CHUNK_OVERLAP")
    top_k: int = Field(default=6, alias="TOP_K")

    @property
    def dsn(self) -> str:
        """asyncpg-compatible DSN. Azure Postgres requires SSL."""
        if self.database_url:
            return self.database_url
        return (
            f"postgresql://{self.pguser}:{self.pgpassword}"
            f"@{self.pghost}:{self.pgport}/{self.pgdatabase}?sslmode=require"
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()
