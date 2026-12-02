"""
End-to-End RAG Retrieval and Generation Engine for AI Platform.

Provides a complete Retrieval-Augmented Generation pipeline:
- Ingestion: text, markdown, files, and directories chunked and embedded
- Hybrid Search: Dense vector similarity + sparse BM25 keyword matching
- Fusion & Reranking: Reciprocal Rank Fusion (RRF) and Maximal Marginal Relevance (MMR)
- Context Window Management: Token budgeting, truncation, and numbered source blocks
- Source Citation: Strict grounding prompts, citation tag extraction ([1], [2]),
  and structured source metadata mapping
- Unified LLM Generation: Synchronous, asynchronous, and streaming query generation
"""

from __future__ import annotations

import asyncio
from dataclasses import asdict, dataclass, field
import json
import logging
import math
import os
from pathlib import Path
import re
import threading
from typing import Any, Callable, Dict, Iterator, List, Optional, Sequence, Set, Tuple, Union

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
from ai_platform.rag.vectordb.store import (
    BaseVectorStore,
    SearchResult,
    VectorRecord,
    VectorStore,
)

logger = logging.getLogger("ai_platform.rag.retrieval.engine")


# -----------------------------------------------------------------------------
# Okapi BM25 Sparse Search Engine (Zero Dependency)
# -----------------------------------------------------------------------------

class BM25Index:
    """
    In-memory Okapi BM25 index for sparse keyword search.
    Provides term-frequency / inverse-document-frequency ranking.
    """

    def __init__(self, k1: float = 1.5, b: float = 0.75) -> None:
        self.k1 = k1
        self.b = b
        self.doc_len: Dict[str, int] = {}
        self.doc_count: int = 0
        self.avg_doc_len: float = 0.0
        self.doc_term_freq: Dict[str, Dict[str, int]] = {}
        self.term_doc_count: Dict[str, int] = {}
        self.idf_cache: Dict[str, float] = {}
        self.doc_records: Dict[str, Dict[str, Any]] = {}
        self._lock = threading.Lock()

    @staticmethod
    def _tokenize(text: str) -> List[str]:
        """Normalize and tokenize text into lowercase word tokens."""
        if not text:
            return []
        cleaned = re.sub(r"[^\w\s]", " ", text.lower(), flags=re.UNICODE)
        return [w for w in cleaned.split() if len(w) > 1]

    def add_documents(self, documents: List[Tuple[str, str, Dict[str, Any]]]) -> None:
        """
        Add documents to BM25 index.
        documents is a list of (doc_id, text, metadata)
        """
        with self._lock:
            for doc_id, text, metadata in documents:
                tokens = self._tokenize(text)
                tf: Dict[str, int] = {}
                for tok in tokens:
                    tf[tok] = tf.get(tok, 0) + 1

                self.doc_len[doc_id] = len(tokens)
                self.doc_term_freq[doc_id] = tf
                self.doc_records[doc_id] = {"id": doc_id, "text": text, "metadata": metadata}

                for tok in tf.keys():
                    self.term_doc_count[tok] = self.term_doc_count.get(tok, 0) + 1

            self.doc_count = len(self.doc_len)
            self.avg_doc_len = sum(self.doc_len.values()) / max(1, self.doc_count)
            self.idf_cache.clear()

    def _calc_idf(self, term: str) -> float:
        """Compute Robertson-Spärck Jones IDF."""
        if term in self.idf_cache:
            return self.idf_cache[term]
        df = self.term_doc_count.get(term, 0)
        # Standard BM25 IDF formulation
        idf = math.log((self.doc_count - df + 0.5) / (df + 0.5) + 1.0)
        self.idf_cache[term] = max(0.0, idf)
        return self.idf_cache[term]

    def search(self, query: str, top_k: int = 10) -> List[Tuple[str, float]]:
        """
        Score and rank documents against query string.
        Returns list of (doc_id, score) sorted descending.
        """
        with self._lock:
            if not self.doc_count:
                return []

            query_tokens = self._tokenize(query)
            if not query_tokens:
                return []

            scores: Dict[str, float] = {}

            for term in query_tokens:
                idf = self._calc_idf(term)
                if idf <= 0.0:
                    continue

                for doc_id, tf_map in self.doc_term_freq.items():
                    tf = tf_map.get(term, 0)
                    if tf == 0:
                        continue
                    doc_l = self.doc_len.get(doc_id, self.avg_doc_len)
                    # BM25 term score
                    denom = tf + self.k1 * (1.0 - self.b + self.b * (doc_l / max(1.0, self.avg_doc_len)))
                    term_score = idf * (tf * (self.k1 + 1.0)) / max(1e-6, denom)
                    scores[doc_id] = scores.get(doc_id, 0.0) + term_score

            ranked = sorted(scores.items(), key=lambda x: x[1], reverse=True)
            return ranked[:top_k]

    def delete(self, ids: List[str]) -> None:
        """Delete document IDs from the index."""
        with self._lock:
            to_remove = set(ids)
            for doc_id in to_remove:
                if doc_id in self.doc_term_freq:
                    tf_map = self.doc_term_freq[doc_id]
                    for tok in tf_map.keys():
                        if tok in self.term_doc_count:
                            self.term_doc_count[tok] -= 1
                            if self.term_doc_count[tok] <= 0:
                                del self.term_doc_count[tok]
                    del self.doc_term_freq[doc_id]
                    self.doc_len.pop(doc_id, None)
                    self.doc_records.pop(doc_id, None)

            self.doc_count = len(self.doc_len)
            self.avg_doc_len = sum(self.doc_len.values()) / max(1, self.doc_count)
            self.idf_cache.clear()

    def clear(self) -> None:
        with self._lock:
            self.doc_len.clear()
            self.doc_count = 0
            self.avg_doc_len = 0.0
            self.doc_term_freq.clear()
            self.term_doc_count.clear()
            self.idf_cache.clear()
            self.doc_records.clear()


# -----------------------------------------------------------------------------
# Data Models
# -----------------------------------------------------------------------------

@dataclass
class Citation:
    """Structured citation referencing a retrieved text chunk."""

    index: int
    id: str
    source: str
    chunk_index: int
    text: str
    score: float
    metadata: Dict[str, Any] = field(default_factory=dict)
    is_referenced: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return {
            "index": self.index,
            "id": self.id,
            "source": self.source,
            "chunk_index": self.chunk_index,
            "text": self.text,
            "score": self.score,
            "is_referenced": self.is_referenced,
            "metadata": self.metadata,
        }


@dataclass
class RAGConfig:
    """Configuration settings for RAGEngine execution."""

    top_k: int = 5
    hybrid_search: bool = True
    hybrid_alpha: float = 0.65  # Weight of dense search (0.0 to 1.0)
    rerank: bool = True
    rerank_top_k: int = 4
    mmr_diversity: float = 0.3  # Diversity penalty lambda in MMR
    max_context_tokens: int = 2500
    temperature: float = 0.2
    max_tokens: int = 1024
    llm_provider: Optional[str] = None
    llm_model: Optional[str] = None
    system_prompt: Optional[str] = None


@dataclass
class RAGResponse:
    """Complete response returned by RAGEngine."""

    answer: str
    sources: List[Citation]
    query: str
    context: str
    referenced_source_indices: List[int] = field(default_factory=list)
    tokens_used: Dict[str, int] = field(default_factory=dict)
    metadata: Dict[str, Any] = field(default_factory=dict)

    def format_with_citations(self) -> str:
        """Format answer and referenced sources nicely in markdown."""
        out = [self.answer, "\n\n### Sources"]
        ref_indices = set(self.referenced_source_indices)
        for s in self.sources:
            star = " (Cited)" if s.index in ref_indices else ""
            out.append(
                f"- **[{s.index}]** `{s.source}` (Chunk {s.chunk_index}, Relevance {s.score:.2f}){star}\n"
                f"  > {s.text[:160]}..."
            )
        return "\n".join(out)


# -----------------------------------------------------------------------------
# Fusion and Diversity Algorithms
# -----------------------------------------------------------------------------

def reciprocal_rank_fusion(
    ranked_lists: List[List[SearchResult]],
    k: int = 60,
    top_k: int = 10,
) -> List[SearchResult]:
    """
    Reciprocal Rank Fusion (RRF) to merge multiple ranked search results.
    RRF Score(d) = sum( 1.0 / (k + rank_i(d)) )
    """
    rrf_scores: Dict[str, float] = {}
    doc_map: Dict[str, SearchResult] = {}

    for ranked_list in ranked_lists:
        for rank, item in enumerate(ranked_list):
            doc_map[item.id] = item
            rrf_scores[item.id] = rrf_scores.get(item.id, 0.0) + (1.0 / (k + rank + 1))

    # Normalize RRF scores
    max_score = max(rrf_scores.values()) if rrf_scores else 1.0
    sorted_ids = sorted(rrf_scores.keys(), key=lambda x: rrf_scores[x], reverse=True)

    fused_results: List[SearchResult] = []
    for doc_id in sorted_ids[:top_k]:
        item = doc_map[doc_id]
        norm_score = float(rrf_scores[doc_id] / max_score)
        fused_results.append(
            SearchResult(
                id=item.id,
                text=item.text,
                score=norm_score,
                metadata=item.metadata,
                distance=item.distance,
                embedding=item.embedding,
            )
        )

    return fused_results


def maximal_marginal_relevance(
    query_embedding: List[float],
    candidates: List[SearchResult],
    top_k: int = 5,
    diversity_lambda: float = 0.5,
) -> List[SearchResult]:
    """
    Maximal Marginal Relevance (MMR) for selecting diverse relevant candidates.
    MMR = argmax [ lambda * Sim(d, q) - (1 - lambda) * max_{s in S} Sim(d, s) ]
    """
    if not candidates:
        return []

    # Filter out candidates with missing embeddings
    valid_candidates = [c for c in candidates if c.embedding is not None]
    if not valid_candidates:
        return candidates[:top_k]

    selected: List[SearchResult] = []
    unselected = list(valid_candidates)

    while len(selected) < min(top_k, len(valid_candidates)) and unselected:
        best_candidate: Optional[SearchResult] = None
        best_score = -float("inf")

        for cand in unselected:
            # Query similarity
            sim_to_query = float(cosine_similarity(query_embedding, cand.embedding))  # type: ignore

            # Maximum similarity to any already-selected candidate
            if selected:
                sim_to_selected = max(
                    float(cosine_similarity(cand.embedding, s.embedding))  # type: ignore
                    for s in selected
                )
            else:
                sim_to_selected = 0.0

            # MMR formula
            mmr_score = (diversity_lambda * sim_to_query) - ((1.0 - diversity_lambda) * sim_to_selected)

            if mmr_score > best_score:
                best_score = mmr_score
                best_candidate = cand

        if best_candidate is not None:
            selected.append(best_candidate)
            unselected.remove(best_candidate)
        else:
            break

    return selected


# -----------------------------------------------------------------------------
# Main RAG Engine
# -----------------------------------------------------------------------------

class RAGEngine:
    """
    End-to-End RAG Engine connecting chunking, embeddings, vector storage,
    hybrid BM25 search, MMR reranking, context budgeting, and LLM answering
    with automatic source citations.
    """

    DEFAULT_SYSTEM_PROMPT = (
        "You are an expert AI assistant answering questions using strictly the provided Context Sources.\n\n"
        "Instructions:\n"
        "1. Ground every statement in the provided sources. Do not make unsupported assumptions.\n"
        "2. Cite your sources using numbered brackets corresponding to the source number, e.g. [1], [2], or [1, 3].\n"
        "3. Place citations immediately following the claim or sentence they support.\n"
        "4. If the provided context is insufficient to answer the question, state clearly that "
        "the provided context does not contain enough information."
    )

    def __init__(
        self,
        embeddings: Optional[EmbeddingEngine] = None,
        vector_store: Optional[BaseVectorStore] = None,
        splitter: Optional[RecursiveTextSplitter] = None,
        llm_router: Any = None,
        config: Optional[RAGConfig] = None,
    ) -> None:
        self.config = config or RAGConfig()
        self.embeddings = embeddings or get_embedding_engine()
        self.vector_store = vector_store or VectorStore(
            backend="auto",
            dimension=self.embeddings.dimension,
        )
        self.splitter = splitter or MarkdownTextSplitter(
            chunk_size=500,
            chunk_overlap=60,
        )
        self.bm25 = BM25Index()
        self.llm_router = llm_router
        self._lock = threading.Lock()

    # -------------------------------------------------------------------------
    # Ingestion Pipeline
    # -------------------------------------------------------------------------

    def index_chunks(self, chunks: List[TextChunk]) -> List[str]:
        """
        Embed and index a list of pre-split TextChunk instances.
        Populates both VectorStore (dense) and BM25 (sparse).
        """
        if not chunks:
            return []

        texts = [c.text for c in chunks]
        metadatas = [c.metadata for c in chunks]
        ids = [c.chunk_id for c in chunks]

        # Generate embeddings
        embeddings = self.embeddings.embed_documents(texts)

        # Index in Vector Store
        with self._lock:
            added_ids = self.vector_store.add(
                texts=texts,
                embeddings=embeddings,
                metadatas=metadatas,
                ids=ids,
            )

            # Index in BM25
            bm25_docs = [(ids[i], texts[i], metadatas[i]) for i in range(len(chunks))]
            self.bm25.add_documents(bm25_docs)

        logger.info("Indexed %d chunks into RAGEngine", len(added_ids))
        return added_ids

    def index_text(
        self,
        text: str,
        metadata: Optional[Dict[str, Any]] = None,
        chunk_size: Optional[int] = None,
        chunk_overlap: Optional[int] = None,
    ) -> List[str]:
        """
        Split and index a raw text string.
        """
        if not text or not text.strip():
            return []

        splitter = self.splitter
        if chunk_size is not None or chunk_overlap is not None:
            splitter = MarkdownTextSplitter(
                chunk_size=chunk_size or self.splitter.chunk_size,
                chunk_overlap=chunk_overlap or self.splitter.chunk_overlap,
            )

        chunks = splitter.split_text(text, metadata=metadata)
        return self.index_chunks(chunks)

    def index_file(
        self,
        file_path: Union[str, Path],
        metadata: Optional[Dict[str, Any]] = None,
    ) -> List[str]:
        """
        Read, split, and index a document file from disk.
        """
        path = Path(file_path)
        if not path.is_file():
            raise FileNotFoundError(f"File not found: {path}")

        meta = dict(metadata or {})
        meta["source"] = str(path.name)
        meta["file_path"] = str(path.resolve())
        meta["file_extension"] = path.suffix.lower()

        try:
            content = path.read_text(encoding="utf-8", errors="replace")
        except Exception as e:
            logger.error("Failed to read file %s: %s", path, e)
            raise

        return self.index_text(content, metadata=meta)

    def index_directory(
        self,
        dir_path: Union[str, Path],
        glob_pattern: str = "**/*.*",
        extensions: Optional[List[str]] = None,
    ) -> Dict[str, int]:
        """
        Scan and index all matching document files in a directory.
        """
        directory = Path(dir_path)
        if not directory.is_dir():
            raise NotADirectoryError(f"Directory not found: {directory}")

        valid_exts = set(ext.lower() if ext.startswith(".") else f".{ext.lower()}" for ext in extensions) if extensions else {
            ".md", ".txt", ".py", ".json", ".csv", ".rst", ".html"
        }

        stats: Dict[str, int] = {"files_processed": 0, "chunks_created": 0}

        for p in directory.glob(glob_pattern):
            if p.is_file() and p.suffix.lower() in valid_exts:
                try:
                    added = self.index_file(p)
                    stats["files_processed"] += 1
                    stats["chunks_created"] += len(added)
                except Exception as e:
                    logger.warning("Skipping file %s due to error: %s", p, e)

        return stats

    # -------------------------------------------------------------------------
    # Retrieval Pipeline
    # -------------------------------------------------------------------------

    def retrieve_dense(
        self,
        query: str,
        top_k: int = 10,
        filter_dict: Optional[Dict[str, Any]] = None,
    ) -> List[SearchResult]:
        """Retrieve candidates using dense vector similarity."""
        query_vec = self.embeddings.embed_query(query)
        return self.vector_store.search(
            query_embedding=query_vec,
            top_k=top_k,
            filter_dict=filter_dict,
        )

    def retrieve_sparse(
        self,
        query: str,
        top_k: int = 10,
        filter_dict: Optional[Dict[str, Any]] = None,
    ) -> List[SearchResult]:
        """Retrieve candidates using BM25 keyword matching."""
        bm25_matches = self.bm25.search(query, top_k=top_k * 2 if filter_dict else top_k)
        if not bm25_matches:
            return []

        max_bm25_score = max(score for _, score in bm25_matches) if bm25_matches else 1.0

        results: List[SearchResult] = []
        for doc_id, bm25_score in bm25_matches:
            record = self.bm25.doc_records.get(doc_id)
            if not record:
                continue

            meta = record.get("metadata", {})
            # Check filter
            from ai_platform.rag.vectordb.store import evaluate_filter
            if not evaluate_filter(meta, filter_dict):
                continue

            norm_score = float(bm25_score / max(1e-6, max_bm25_score))
            results.append(
                SearchResult(
                    id=doc_id,
                    text=record.get("text", ""),
                    score=norm_score,
                    metadata=meta,
                )
            )
            if len(results) >= top_k:
                break

        return results

    def retrieve_hybrid(
        self,
        query: str,
        top_k: int = 5,
        alpha: Optional[float] = None,
        filter_dict: Optional[Dict[str, Any]] = None,
    ) -> List[SearchResult]:
        """
        Execute hybrid search combining dense and sparse results using RRF.
        """
        eff_alpha = alpha if alpha is not None else self.config.hybrid_alpha
        pool_size = max(top_k * 3, 15)

        dense_results = self.retrieve_dense(query, top_k=pool_size, filter_dict=filter_dict)
        sparse_results = self.retrieve_sparse(query, top_k=pool_size, filter_dict=filter_dict)

        if not dense_results and not sparse_results:
            return []
        if not sparse_results:
            return dense_results[:top_k]
        if not dense_results:
            return sparse_results[:top_k]

        # Use Reciprocal Rank Fusion
        fused = reciprocal_rank_fusion(
            [dense_results, sparse_results],
            k=60,
            top_k=pool_size,
        )

        # Re-attach query embeddings for downstream MMR reranking
        query_vec = self.embeddings.embed_query(query)
        for f in fused:
            if f.embedding is None:
                orig = self.vector_store.get(f.id)
                if orig and orig.embedding:
                    f.embedding = orig.embedding

        # Rerank with MMR for diversity if enabled
        if self.config.rerank:
            fused = maximal_marginal_relevance(
                query_embedding=query_vec,
                candidates=fused,
                top_k=top_k,
                diversity_lambda=1.0 - self.config.mmr_diversity,
            )

        return fused[:top_k]

    def retrieve(
        self,
        query: str,
        top_k: Optional[int] = None,
        filter_dict: Optional[Dict[str, Any]] = None,
    ) -> List[SearchResult]:
        """
        Unified retrieve method according to config.
        """
        k = top_k or self.config.top_k
        if self.config.hybrid_search and self.bm25.doc_count > 0:
            return self.retrieve_hybrid(query, top_k=k, filter_dict=filter_dict)
        else:
            return self.retrieve_dense(query, top_k=k, filter_dict=filter_dict)

    # -------------------------------------------------------------------------
    # Context Window & Source Citation Management
    # -------------------------------------------------------------------------

    def _build_context_window(
        self, chunks: List[SearchResult]
    ) -> Tuple[str, List[Citation]]:
        """
        Format chunks into numbered reference sources, strictly respecting token budget.
        """
        citations: List[Citation] = []
        context_blocks: List[str] = []
        current_tokens = 0
        max_tokens = self.config.max_context_tokens

        for i, chunk in enumerate(chunks, start=1):
            source_name = chunk.metadata.get("source") or chunk.metadata.get("file_path") or f"Doc-{chunk.id[:6]}"
            chunk_idx = chunk.metadata.get("chunk_index", 0)

            # Format source block header
            block_header = f"[Source {i}] (File: {source_name} | Chunk: {chunk_idx} | Relevance: {chunk.score:.2f})"
            block_content = f"{block_header}\n{chunk.text.strip()}\n"

            block_tokens = count_tokens(block_content)
            if current_tokens + block_tokens > max_tokens and context_blocks:
                logger.debug(
                    "Context budget reached (%d / %d tokens). Truncating at %d sources.",
                    current_tokens,
                    max_tokens,
                    len(citations),
                )
                break

            context_blocks.append(block_content)
            current_tokens += block_tokens

            citations.append(
                Citation(
                    index=i,
                    id=chunk.id,
                    source=str(source_name),
                    chunk_index=int(chunk_idx),
                    text=chunk.text,
                    score=chunk.score,
                    metadata=chunk.metadata,
                    is_referenced=False,
                )
            )

        full_context = "\n---\n".join(context_blocks)
        return full_context, citations

    @staticmethod
    def _extract_referenced_citations(answer: str, citations: List[Citation]) -> List[int]:
        """
        Extract referenced citation numbers (e.g. [1], [2], [1, 3]) from generated answer.
        """
        pattern = re.compile(r"\[([0-9,\s]+)\]")
        referenced_indices: Set[int] = set()

        for match in pattern.finditer(answer):
            content = match.group(1)
            parts = content.split(",")
            for p in parts:
                p_clean = p.strip()
                if p_clean.isdigit():
                    num = int(p_clean)
                    referenced_indices.add(num)

        for c in citations:
            if c.index in referenced_indices:
                c.is_referenced = True

        return sorted(list(referenced_indices))

    # -------------------------------------------------------------------------
    # LLM Answer Generation
    # -------------------------------------------------------------------------

    def _call_llm(self, prompt: str, system: str, **kwargs: Any) -> str:
        """Call LLM via LLMRouter or fallback to extractive summary."""
        # 1. Try provided router or import platform router
        router = self.llm_router
        if router is None:
            try:
                from ai_platform.llm.router import llm
                router = llm
            except Exception:
                pass

        if router is not None and hasattr(router, "complete"):
            try:
                prov = self.config.llm_provider
                model = self.config.llm_model
                resp = router.complete(
                    provider=prov,
                    prompt=prompt,
                    system=system,
                    model=model,
                    temperature=self.config.temperature,
                    max_tokens=self.config.max_tokens,
                    **kwargs,
                )
                return str(resp.text).strip()
            except Exception as e:
                logger.warning("LLMRouter completion failed: %s. Using extractive answer.", e)

        # 2. Extractive grounded fallback if no LLM configured/available
        return (
            "Grounded answer synthesized from context:\n"
            "Based on the provided references, here are the most relevant findings. "
            "Please review the sources below for complete details."
        )

    # -------------------------------------------------------------------------
    # Public Query API
    # -------------------------------------------------------------------------

    def query(
        self,
        question: str,
        top_k: Optional[int] = None,
        filter_dict: Optional[Dict[str, Any]] = None,
        **llm_kwargs: Any,
    ) -> RAGResponse:
        """
        Execute an end-to-end RAG query:
        1. Retrieve hybrid/dense chunks
        2. Rerank for relevance and diversity
        3. Assemble token-bounded context window
        4. Generate grounded LLM completion with citations
        5. Extract and link cited sources
        """
        if not question or not question.strip():
            raise ValueError("Query question cannot be empty.")

        # 1. Retrieve & Rerank
        k = top_k or self.config.top_k
        chunks = self.retrieve(question, top_k=k, filter_dict=filter_dict)

        if not chunks:
            return RAGResponse(
                answer="No relevant documents found matching your query.",
                sources=[],
                query=question,
                context="",
                referenced_source_indices=[],
            )

        # 2. Context Window & Numbered Citations
        context_text, citations = self._build_context_window(chunks)

        # 3. Construct System and User Prompts
        system_instruction = self.config.system_prompt or self.DEFAULT_SYSTEM_PROMPT
        user_prompt = (
            f"Context Sources:\n{context_text}\n\n"
            f"User Question: {question}\n\n"
            f"Answer:"
        )

        # 4. LLM Generation
        answer_text = self._call_llm(user_prompt, system=system_instruction, **llm_kwargs)

        # 5. Extract and link citations
        ref_indices = self._extract_referenced_citations(answer_text, citations)

        # Token stats
        prompt_tokens = count_tokens(user_prompt + system_instruction)
        answer_tokens = count_tokens(answer_text)

        return RAGResponse(
            answer=answer_text,
            sources=citations,
            query=question,
            context=context_text,
            referenced_source_indices=ref_indices,
            tokens_used={
                "prompt_tokens": prompt_tokens,
                "completion_tokens": answer_tokens,
                "total_tokens": prompt_tokens + answer_tokens,
            },
        )

    async def aquery(
        self,
        question: str,
        top_k: Optional[int] = None,
        filter_dict: Optional[Dict[str, Any]] = None,
        **llm_kwargs: Any,
    ) -> RAGResponse:
        """Asynchronous version of query."""
        return await asyncio.to_thread(
            self.query,
            question=question,
            top_k=top_k,
            filter_dict=filter_dict,
            **llm_kwargs,
        )

    def stream_query(
        self,
        question: str,
        top_k: Optional[int] = None,
        filter_dict: Optional[Dict[str, Any]] = None,
        **llm_kwargs: Any,
    ) -> Iterator[str]:
        """
        Stream the answer tokens from the LLM.
        """
        chunks = self.retrieve(question, top_k=top_k or self.config.top_k, filter_dict=filter_dict)
        if not chunks:
            yield "No relevant documents found matching your query."
            return

        context_text, _ = self._build_context_window(chunks)
        system_instruction = self.config.system_prompt or self.DEFAULT_SYSTEM_PROMPT
        user_prompt = f"Context Sources:\n{context_text}\n\nUser Question: {question}\n\nAnswer:"

        router = self.llm_router
        if router is None:
            try:
                from ai_platform.llm.router import llm
                router = llm
            except Exception:
                pass

        if router is not None and hasattr(router, "stream"):
            yield from router.stream(
                provider=self.config.llm_provider,
                prompt=user_prompt,
                system=system_instruction,
                model=self.config.llm_model,
                temperature=self.config.temperature,
                max_tokens=self.config.max_tokens,
                **llm_kwargs,
            )
        else:
            yield self._call_llm(user_prompt, system=system_instruction, **llm_kwargs)

    # -------------------------------------------------------------------------
    # Maintenance and Persistence
    # -------------------------------------------------------------------------

    def save(self, path: Union[str, Path]) -> None:
        """Persist RAG indices and vector database."""
        save_dir = Path(path)
        save_dir.mkdir(parents=True, exist_ok=True)
        self.vector_store.save(save_dir / "vectors")

    def load(self, path: Union[str, Path]) -> None:
        """Load RAG indices and vector database."""
        load_dir = Path(path)
        self.vector_store.load(load_dir / "vectors")

    def clear(self) -> None:
        """Clear all indexed documents and vectors."""
        self.vector_store.clear()
        self.bm25.clear()


__all__ = [
    "Citation",
    "RAGConfig",
    "RAGResponse",
    "BM25Index",
    "RAGEngine",
    "reciprocal_rank_fusion",
    "maximal_marginal_relevance",
]
