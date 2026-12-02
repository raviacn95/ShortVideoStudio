"""
Unified Embedding Engine for AI Platform.

Provides embedding generation with:
- sentence-transformers ('all-MiniLM-L6-v2') as primary local model
- Cascading fallback to OpenAI ('text-embedding-3-small') and Gemini ('text-embedding-004')
- Deterministic mock/hash fallback for offline and test environments
- Thread-safe lazy loading of models and API clients
- Batch processing with configurable chunk sizes
- Vector normalization (L2 norm) for unit-vector cosine similarity
- Cosine similarity computation for 1D vectors and 2D matrices
- Synchronous and asynchronous embedding interfaces
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
import hashlib
import logging
import math
import os
import threading
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple, Union

try:
    import numpy as np
    HAS_NUMPY = True
except ImportError:  # pragma: no cover
    HAS_NUMPY = False
    np = None  # type: ignore

logger = logging.getLogger("ai_platform.rag.embeddings.engine")


# -----------------------------------------------------------------------------
# Configuration Dataclass
# -----------------------------------------------------------------------------

@dataclass
class EmbeddingConfig:
    """Configuration options for EmbeddingEngine."""

    primary_provider: str = "sentence-transformers"
    local_model_name: str = "all-MiniLM-L6-v2"
    openai_model_name: str = "text-embedding-3-small"
    gemini_model_name: str = "text-embedding-004"
    batch_size: int = 32
    normalize_embeddings: bool = True
    device: Optional[str] = None
    fallback_chain: List[str] = field(
        default_factory=lambda: ["sentence-transformers", "gemini", "openai", "mock"]
    )
    max_retries: int = 2
    timeout: float = 30.0


# -----------------------------------------------------------------------------
# Cosine Similarity Functions
# -----------------------------------------------------------------------------

def _l2_normalize_vector(vec: Sequence[float]) -> List[float]:
    """Normalize a vector to unit length (L2 norm) in pure Python."""
    norm = math.sqrt(sum(x * x for x in vec))
    if norm == 0.0:
        return list(vec)
    return [x / norm for x in vec]


def cosine_similarity(
    a: Union[Sequence[float], "np.ndarray"],
    b: Union[Sequence[float], Sequence[Sequence[float]], "np.ndarray"],
) -> Union[float, List[float], "np.ndarray"]:
    """
    Compute cosine similarity between:
    - Two 1D vectors -> returns float in [-1.0, 1.0]
    - One 1D vector and a 2D matrix of vectors -> returns 1D array of similarities
    - Two 2D matrices -> returns 2D similarity matrix

    Handles both NumPy arrays and pure Python sequences.
    """
    if HAS_NUMPY:
        arr_a = np.asarray(a, dtype=np.float32)
        arr_b = np.asarray(b, dtype=np.float32)

        # 1D vs 1D
        if arr_a.ndim == 1 and arr_b.ndim == 1:
            norm_a = np.linalg.norm(arr_a)
            norm_b = np.linalg.norm(arr_b)
            if norm_a == 0.0 or norm_b == 0.0:
                return 0.0
            return float(np.dot(arr_a, arr_b) / (norm_a * norm_b))

        # 1D vs 2D
        if arr_a.ndim == 1 and arr_b.ndim == 2:
            norm_a = np.linalg.norm(arr_a)
            norm_b = np.linalg.norm(arr_b, axis=1)
            norm_prod = norm_a * norm_b
            norm_prod = np.where(norm_prod == 0.0, 1e-12, norm_prod)
            dots = np.dot(arr_b, arr_a)
            return (dots / norm_prod)

        # 2D vs 2D
        if arr_a.ndim == 2 and arr_b.ndim == 2:
            norm_a = np.linalg.norm(arr_a, axis=1, keepdims=True)
            norm_b = np.linalg.norm(arr_b, axis=1, keepdims=True)
            norm_a = np.where(norm_a == 0.0, 1e-12, norm_a)
            norm_b = np.where(norm_b == 0.0, 1e-12, norm_b)
            a_normed = arr_a / norm_a
            b_normed = arr_b / norm_b
            return np.dot(a_normed, b_normed.T)

    # Pure Python fallback
    if isinstance(b, (list, tuple)) and len(b) > 0 and isinstance(b[0], (list, tuple)):
        # 1D vs 2D list
        vec_a = _l2_normalize_vector(a)  # type: ignore
        results: List[float] = []
        for vec_b in b:
            norm_b = _l2_normalize_vector(vec_b)  # type: ignore
            dot = sum(x * y for x, y in zip(vec_a, norm_b))
            results.append(dot)
        return results
    else:
        # 1D vs 1D
        norm_a = math.sqrt(sum(x * x for x in a))  # type: ignore
        norm_b = math.sqrt(sum(y * y for y in b))  # type: ignore
        if norm_a == 0.0 or norm_b == 0.0:
            return 0.0
        dot = sum(x * y for x, y in zip(a, b))  # type: ignore
        return float(dot / (norm_a * norm_b))


# -----------------------------------------------------------------------------
# Main Embedding Engine
# -----------------------------------------------------------------------------

class EmbeddingEngine:
    """
    Unified embedding engine with lazy-loading, cascading fallback,
    batching, normalization, and similarity search.
    """

    DEFAULT_DIMENSIONS: Dict[str, int] = {
        "all-MiniLM-L6-v2": 384,
        "text-embedding-3-small": 1536,
        "text-embedding-3-large": 3072,
        "text-embedding-ada-002": 1536,
        "text-embedding-004": 768,
        "mock": 384,
    }

    def __init__(self, config: Optional[EmbeddingConfig] = None) -> None:
        self.config = config or EmbeddingConfig()

        # Lazy model references
        self._local_model: Any = None
        self._openai_client: Any = None
        self._gemini_client: Any = None

        # Thread safety lock
        self._lock = threading.Lock()

        # Cache of calculated dimension and active provider
        self._dimension: Optional[int] = None
        self._active_provider: Optional[str] = None
        self._is_loaded = False

    # -------------------------------------------------------------------------
    # Properties
    # -------------------------------------------------------------------------

    @property
    def dimension(self) -> int:
        """Return the embedding dimension of the current active model."""
        if self._dimension is not None:
            return self._dimension

        # Determine estimated dimension from config
        prov = self.config.primary_provider.lower()
        if "sentence" in prov or "local" in prov or "minilm" in prov:
            self._dimension = self.DEFAULT_DIMENSIONS.get(self.config.local_model_name, 384)
        elif "gemini" in prov:
            self._dimension = self.DEFAULT_DIMENSIONS.get(self.config.gemini_model_name, 768)
        elif "openai" in prov:
            self._dimension = self.DEFAULT_DIMENSIONS.get(self.config.openai_model_name, 1536)
        else:
            self._dimension = 384
        return self._dimension

    @property
    def active_provider(self) -> str:
        """Return the name of the provider last used successfully."""
        return self._active_provider or self.config.primary_provider

    # -------------------------------------------------------------------------
    # Lazy Loader Handlers
    # -------------------------------------------------------------------------

    def _get_local_model(self) -> Any:
        """Lazy load sentence-transformers SentenceTransformer model."""
        if self._local_model is not None:
            return self._local_model

        with self._lock:
            if self._local_model is not None:
                return self._local_model

            try:
                from sentence_transformers import SentenceTransformer
            except ImportError as e:
                raise ImportError(
                    "sentence-transformers is not installed. "
                    "Install it via 'pip install sentence-transformers' or use an API provider."
                ) from e

            device = self.config.device
            logger.info("Lazy-loading local SentenceTransformer: %s (device=%s)", self.config.local_model_name, device)
            model = SentenceTransformer(self.config.local_model_name, device=device)
            self._local_model = model
            self._dimension = model.get_sentence_embedding_dimension()
            return self._local_model

    def _get_openai_client(self) -> Any:
        """Lazy load OpenAI API client."""
        if self._openai_client is not None:
            return self._openai_client

        with self._lock:
            if self._openai_client is not None:
                return self._openai_client

            api_key = os.getenv("OPENAI_API_KEY")
            if not api_key:
                try:
                    from ai_platform.common.config.settings import get_settings
                    api_key = get_settings().get_api_key("openai")
                except Exception:
                    pass

            if not api_key:
                raise ValueError("OPENAI_API_KEY environment variable is not configured.")

            try:
                from openai import OpenAI
            except ImportError as e:
                raise ImportError(
                    "openai package is not installed. Install via 'pip install openai'."
                ) from e

            self._openai_client = OpenAI(api_key=api_key, timeout=self.config.timeout)
            return self._openai_client

    def _get_gemini_client(self) -> Any:
        """Lazy load Google Gemini Client."""
        if self._gemini_client is not None:
            return self._gemini_client

        with self._lock:
            if self._gemini_client is not None:
                return self._gemini_client

            api_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
            if not api_key:
                try:
                    from ai_platform.common.config.settings import get_settings
                    api_key = get_settings().get_api_key("gemini") or get_settings().get_api_key("google")
                except Exception:
                    pass

            if not api_key:
                raise ValueError("GEMINI_API_KEY / GOOGLE_API_KEY is not configured.")

            try:
                from google import genai
            except ImportError as e:
                raise ImportError(
                    "google-genai package is not installed. Install via 'pip install google-genai'."
                ) from e

            self._gemini_client = genai.Client(api_key=api_key)
            return self._gemini_client

    def load(self) -> "EmbeddingEngine":
        """
        Explicitly pre-load the primary model if desired.
        Otherwise loading happens lazily on first embedding call.
        """
        try:
            self._get_provider_executor(self.config.primary_provider)
            self._is_loaded = True
        except Exception as e:
            logger.warning("Pre-loading primary provider '%s' failed: %s", self.config.primary_provider, e)
        return self

    # -------------------------------------------------------------------------
    # Provider Executors
    # -------------------------------------------------------------------------

    def _embed_local(self, texts: List[str]) -> List[List[float]]:
        """Generate embeddings using local sentence-transformers."""
        model = self._get_local_model()
        # SentenceTransformer handles batching and normalization natively
        embeddings = model.encode(
            texts,
            batch_size=self.config.batch_size,
            show_progress_bar=False,
            normalize_embeddings=self.config.normalize_embeddings,
            convert_to_numpy=True,
        )
        return embeddings.tolist()

    def _embed_openai(self, texts: List[str]) -> List[List[float]]:
        """Generate embeddings using OpenAI embeddings API in batches."""
        client = self._get_openai_client()
        model_name = self.config.openai_model_name
        batch_size = min(self.config.batch_size, 100)

        all_embeddings: List[List[float]] = []

        for i in range(0, len(texts), batch_size):
            batch = texts[i : i + batch_size]
            # Replace newlines as recommended by OpenAI docs
            clean_batch = [t.replace("\n", " ") for t in batch]
            response = client.embeddings.create(input=clean_batch, model=model_name)
            batch_vectors = [item.embedding for item in response.data]
            all_embeddings.extend(batch_vectors)

        if self.config.normalize_embeddings:
            all_embeddings = [_l2_normalize_vector(v) for v in all_embeddings]

        return all_embeddings

    def _embed_gemini(self, texts: List[str]) -> List[List[float]]:
        """Generate embeddings using Google Gemini API in batches."""
        client = self._get_gemini_client()
        model_name = self.config.gemini_model_name
        batch_size = min(self.config.batch_size, 50)

        all_embeddings: List[List[float]] = []

        for i in range(0, len(texts), batch_size):
            batch = texts[i : i + batch_size]
            # Call batch embedding
            try:
                result = client.models.embed_content(
                    model=model_name,
                    contents=batch,
                )
                if hasattr(result, "embeddings") and result.embeddings:
                    for emb in result.embeddings:
                        values = getattr(emb, "values", None) or emb
                        all_embeddings.append(list(values))
                elif hasattr(result, "embedding") and result.embedding:
                    values = getattr(result.embedding, "values", None) or result.embedding
                    all_embeddings.append(list(values))
            except Exception as e:
                # Fall back to single-item iteration if batch call fails
                logger.debug("Gemini batch embed failed (%s), falling back to single items", e)
                for item in batch:
                    res = client.models.embed_content(model=model_name, contents=item)
                    vals = res.embedding.values if hasattr(res, "embedding") else res.embeddings[0].values
                    all_embeddings.append(list(vals))

        if self.config.normalize_embeddings:
            all_embeddings = [_l2_normalize_vector(v) for v in all_embeddings]

        return all_embeddings

    def _embed_mock(self, texts: List[str], dim: int = 384) -> List[List[float]]:
        """
        Deterministic, seed-based pseudo-embedding generator.
        Used as reliable fallback when network/APIs are offline.
        """
        all_embeddings: List[List[float]] = []
        for text in texts:
            # Deterministic hash to seed
            h = hashlib.sha256(text.encode("utf-8")).digest()
            vec: List[float] = []
            for i in range(dim):
                byte_val = h[i % len(h)]
                val = (byte_val / 127.5) - 1.0 + math.sin(i * 0.1)
                vec.append(val)

            if self.config.normalize_embeddings:
                vec = _l2_normalize_vector(vec)
            all_embeddings.append(vec)
        return all_embeddings

    def _get_provider_executor(self, provider_name: str) -> Callable[[List[str]], List[List[float]]]:
        """Map provider name to execution function."""
        p = provider_name.lower().strip()
        if "sentence" in p or "local" in p or "minilm" in p:
            return self._embed_local
        elif "openai" in p:
            return self._embed_openai
        elif "gemini" in p or "google" in p:
            return self._embed_gemini
        elif "mock" in p or "fallback" in p:
            return lambda texts: self._embed_mock(texts, self.dimension)
        else:
            raise ValueError(f"Unknown embedding provider: '{provider_name}'")

    # -------------------------------------------------------------------------
    # Cascading Execution
    # -------------------------------------------------------------------------

    def _embed_with_fallback(self, texts: List[str]) -> List[List[float]]:
        """
        Execute embedding with cascading fallback across configured chain.
        """
        if not texts:
            return []

        chain = [self.config.primary_provider]
        for p in self.config.fallback_chain:
            if p not in chain:
                chain.append(p)

        last_error: Optional[Exception] = None

        for provider in chain:
            try:
                executor = self._get_provider_executor(provider)
                vectors = executor(texts)
                if vectors and len(vectors) == len(texts):
                    self._active_provider = provider
                    if self._dimension is None and len(vectors) > 0:
                        self._dimension = len(vectors[0])
                    return vectors
            except Exception as exc:
                last_error = exc
                logger.warning(
                    "Embedding provider '%s' failed: %s. Attempting fallback...",
                    provider,
                    exc,
                )
                continue

        # If all fail, use mock fallback as safety guarantee
        logger.error(
            "All configured embedding providers failed. Last error: %s. Engaging mock generator.",
            last_error,
        )
        self._active_provider = "mock"
        return self._embed_mock(texts, self.dimension)

    # -------------------------------------------------------------------------
    # Public Synchronous API
    # -------------------------------------------------------------------------

    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        """
        Generate embeddings for a list of document texts.

        Args:
            texts: List of document strings

        Returns:
            List of float vectors (each vector is a List[float])
        """
        if not texts:
            return []
        return self._embed_with_fallback(texts)

    def embed_query(self, text: str) -> List[float]:
        """
        Generate embedding for a single search query text.

        Args:
            text: Query string

        Returns:
            Single float vector (List[float])
        """
        if not text:
            return [0.0] * self.dimension
        results = self.embed_documents([text])
        return results[0] if results else [0.0] * self.dimension

    def embed(
        self, text_or_texts: Union[str, List[str]]
    ) -> Union[List[float], List[List[float]]]:
        """
        Convenience wrapper accepting either a single string or list of strings.
        """
        if isinstance(text_or_texts, str):
            return self.embed_query(text_or_texts)
        elif isinstance(text_or_texts, list):
            return self.embed_documents(text_or_texts)
        else:
            raise TypeError(f"Expected str or List[str], got {type(text_or_texts).__name__}")

    def similarity(
        self,
        vec_a: Union[Sequence[float], "np.ndarray"],
        vec_b: Union[Sequence[float], "np.ndarray"],
    ) -> float:
        """Calculate cosine similarity between two vectors."""
        res = cosine_similarity(vec_a, vec_b)
        return float(res) if not isinstance(res, (list, tuple)) else float(res[0])

    def batch_similarity(
        self,
        query_vec: Union[Sequence[float], "np.ndarray"],
        doc_vecs: Union[Sequence[Sequence[float]], "np.ndarray"],
    ) -> List[float]:
        """Calculate cosine similarities between one query and multiple docs."""
        res = cosine_similarity(query_vec, doc_vecs)
        if HAS_NUMPY and isinstance(res, np.ndarray):
            return res.tolist()
        return list(res)  # type: ignore

    # -------------------------------------------------------------------------
    # Public Asynchronous API
    # -------------------------------------------------------------------------

    async def aembed_documents(self, texts: List[str]) -> List[List[float]]:
        """Asynchronously generate embeddings for documents."""
        return await asyncio.to_thread(self.embed_documents, texts)

    async def aembed_query(self, text: str) -> List[float]:
        """Asynchronously generate embedding for a query string."""
        return await asyncio.to_thread(self.embed_query, text)

    async def aembed(
        self, text_or_texts: Union[str, List[str]]
    ) -> Union[List[float], List[List[float]]]:
        """Asynchronously generate embeddings for text or texts."""
        return await asyncio.to_thread(self.embed, text_or_texts)


# -----------------------------------------------------------------------------
# Module Singleton and Factory
# -----------------------------------------------------------------------------

_default_engine: Optional[EmbeddingEngine] = None
_default_engine_lock = threading.Lock()


def get_embedding_engine(config: Optional[EmbeddingConfig] = None) -> EmbeddingEngine:
    """Return a configured or singleton EmbeddingEngine instance."""
    global _default_engine
    if config is not None:
        return EmbeddingEngine(config=config)

    if _default_engine is None:
        with _default_engine_lock:
            if _default_engine is None:
                _default_engine = EmbeddingEngine()
    return _default_engine


__all__ = [
    "EmbeddingConfig",
    "EmbeddingEngine",
    "cosine_similarity",
    "get_embedding_engine",
]
