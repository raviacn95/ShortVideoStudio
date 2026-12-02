"""Embeddings subpackage for RAG."""

from ai_platform.rag.embeddings.engine import (
    EmbeddingConfig,
    EmbeddingEngine,
    cosine_similarity,
    get_embedding_engine,
)

__all__ = [
    "EmbeddingConfig",
    "EmbeddingEngine",
    "cosine_similarity",
    "get_embedding_engine",
]
