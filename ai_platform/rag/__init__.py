"""
AI Platform RAG (Retrieval-Augmented Generation) Subsystem.

Provides unified components for:
- embeddings: local sentence-transformers, OpenAI, Gemini, batching, normalization, cosine similarity
- chunking: recursive text splitting, token-aware, sentence & markdown boundary awareness, metadata preservation
- vectordb: FAISS, ChromaDB, pure-NumPy stores, metadata filtering, unified add/search/delete, persistence
- retrieval: end-to-end RAGEngine, hybrid BM25 + dense search, RRF & MMR reranking, context budgeting, source citations
"""

from ai_platform.rag.chunking.splitter import (
    MarkdownTextSplitter,
    RecursiveTextSplitter,
    TextChunk,
    count_tokens,
    estimate_tokens,
)
from ai_platform.rag.embeddings.engine import (
    EmbeddingConfig,
    EmbeddingEngine,
    cosine_similarity,
    get_embedding_engine,
)
from ai_platform.rag.retrieval.engine import (
    BM25Index,
    Citation,
    RAGConfig,
    RAGEngine,
    RAGResponse,
)
from ai_platform.rag.vectordb.store import (
    BaseVectorStore,
    ChromaVectorStore,
    FAISSVectorStore,
    NumpyVectorStore,
    SearchResult,
    VectorRecord,
    VectorStore,
    evaluate_filter,
)

__all__ = [
    # Embeddings
    "EmbeddingEngine",
    "EmbeddingConfig",
    "cosine_similarity",
    "get_embedding_engine",
    # Chunking
    "TextChunk",
    "RecursiveTextSplitter",
    "MarkdownTextSplitter",
    "count_tokens",
    "estimate_tokens",
    # Vector DB
    "VectorStore",
    "FAISSVectorStore",
    "ChromaVectorStore",
    "NumpyVectorStore",
    "SearchResult",
    "VectorRecord",
    "BaseVectorStore",
    "evaluate_filter",
    # Retrieval & RAG
    "RAGEngine",
    "RAGConfig",
    "RAGResponse",
    "Citation",
    "BM25Index",
]
