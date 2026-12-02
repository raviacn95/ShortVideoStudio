"""
Unified Vector Database Store for AI Platform.

Provides unified vector storage and search with:
- FAISS as primary high-performance vector index (IndexFlatIP / IndexFlatL2)
- ChromaDB as alternative document/collection-based vector store
- Pure NumPy vector store as zero-dependency fallback
- Unified add, search, delete, get, count, and clear methods
- Comprehensive metadata filtering ($eq, $ne, $in, $nin, $gt, $gte, $lt, $lte, $contains, $and, $or)
- Normalized top-K similarity scores (0.0 to 1.0)
- Full disk persistence (save and load)
- Automatic backend selection ('auto', 'faiss', 'chroma', 'numpy')
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import asdict, dataclass, field
import json
import logging
import math
import os
from pathlib import Path
import threading
from typing import Any, Callable, Dict, List, Optional, Sequence, Set, Tuple, Union
import uuid

try:
    import numpy as np
    HAS_NUMPY = True
except ImportError:
    HAS_NUMPY = False
    np = None  # type: ignore

try:
    import faiss
    HAS_FAISS = True
except ImportError:
    HAS_FAISS = False
    faiss = None  # type: ignore

try:
    import chromadb
    HAS_CHROMADB = True
except ImportError:
    HAS_CHROMADB = False
    chromadb = None  # type: ignore

logger = logging.getLogger("ai_platform.rag.vectordb.store")


# -----------------------------------------------------------------------------
# Data Models
# -----------------------------------------------------------------------------

@dataclass
class SearchResult:
    """Standardized search result returned by all vector store backends."""

    id: str
    text: str
    score: float
    metadata: Dict[str, Any] = field(default_factory=dict)
    distance: Optional[float] = None
    embedding: Optional[List[float]] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "text": self.text,
            "score": self.score,
            "metadata": self.metadata,
            "distance": self.distance,
        }


@dataclass
class VectorRecord:
    """Internal record stored in memory or on disk."""

    id: str
    text: str
    embedding: List[float]
    metadata: Dict[str, Any] = field(default_factory=dict)


# -----------------------------------------------------------------------------
# Metadata Filter Evaluator
# -----------------------------------------------------------------------------

def evaluate_filter(metadata: Dict[str, Any], filter_dict: Optional[Dict[str, Any]]) -> bool:
    """
    Evaluate whether a metadata dictionary matches a structured filter condition.

    Supported filters:
    - Equality: {"category": "tech"}
    - Operators:
        - $eq: {"views": {"$eq": 100}}
        - $ne: {"category": {"$ne": "draft"}}
        - $in: {"status": {"$in": ["active", "published"]}}
        - $nin: {"status": {"$nin": ["archived", "deleted"]}}
        - $gt, $gte, $lt, $lte: {"score": {"$gte": 0.8}}
        - $contains: {"tags": {"$contains": "ai"}} (works for strings or lists)
    - Combinators:
        - $and: [{"cat": "tech"}, {"score": {"$gt": 5}}]
        - $or: [{"cat": "tech"}, {"cat": "science"}]
    """
    if not filter_dict:
        return True

    for key, condition in filter_dict.items():
        if key == "$and":
            if not isinstance(condition, list):
                return False
            if not all(evaluate_filter(metadata, sub_f) for sub_f in condition):
                return False
            continue

        if key == "$or":
            if not isinstance(condition, list):
                return False
            if not any(evaluate_filter(metadata, sub_f) for sub_f in condition):
                return False
            continue

        meta_val = metadata.get(key)

        # Complex condition with operator dict
        if isinstance(condition, dict):
            for op, target in condition.items():
                if op == "$eq":
                    if meta_val != target:
                        return False
                elif op == "$ne":
                    if meta_val == target:
                        return False
                elif op == "$in":
                    if not isinstance(target, (list, tuple, set)) or meta_val not in target:
                        return False
                elif op == "$nin":
                    if isinstance(target, (list, tuple, set)) and meta_val in target:
                        return False
                elif op == "$gt":
                    if meta_val is None or meta_val <= target:
                        return False
                elif op == "$gte":
                    if meta_val is None or meta_val < target:
                        return False
                elif op == "$lt":
                    if meta_val is None or meta_val >= target:
                        return False
                elif op == "$lte":
                    if meta_val is None or meta_val > target:
                        return False
                elif op == "$contains":
                    if meta_val is None:
                        return False
                    if isinstance(meta_val, (list, tuple, set)):
                        if target not in meta_val:
                            return False
                    elif isinstance(meta_val, str):
                        if str(target) not in meta_val:
                            return False
                    else:
                        return False
        else:
            # Simple direct equality check
            if meta_val != condition:
                return False

    return True


# -----------------------------------------------------------------------------
# Base Vector Store Interface
# -----------------------------------------------------------------------------

class BaseVectorStore(ABC):
    """Abstract base class defining unified vector store interface."""

    @abstractmethod
    def add(
        self,
        texts: List[str],
        embeddings: List[List[float]],
        metadatas: Optional[List[Dict[str, Any]]] = None,
        ids: Optional[List[str]] = None,
    ) -> List[str]:
        """Add texts and corresponding embeddings to the store."""
        pass

    @abstractmethod
    def search(
        self,
        query_embedding: List[float],
        top_k: int = 5,
        filter_dict: Optional[Dict[str, Any]] = None,
    ) -> List[SearchResult]:
        """Search nearest neighbor vectors with top_k and metadata filtering."""
        pass

    @abstractmethod
    def delete(self, ids: List[str]) -> bool:
        """Delete records by ID list."""
        pass

    @abstractmethod
    def get(self, id: str) -> Optional[SearchResult]:
        """Retrieve single record by ID."""
        pass

    @abstractmethod
    def count(self) -> int:
        """Return total number of vectors in store."""
        pass

    @abstractmethod
    def clear(self) -> None:
        """Clear all records from the store."""
        pass

    @abstractmethod
    def save(self, path: Union[str, Path]) -> None:
        """Persist index and metadata to disk."""
        pass

    @abstractmethod
    def load(self, path: Union[str, Path]) -> None:
        """Load index and metadata from disk."""
        pass


# -----------------------------------------------------------------------------
# Pure NumPy Vector Store (Zero-Dependency Fallback)
# -----------------------------------------------------------------------------

class NumpyVectorStore(BaseVectorStore):
    """
    High-performance pure NumPy vector store with cosine similarity,
    exact nearest-neighbors, metadata filtering, and JSON/NPZ persistence.
    """

    def __init__(self, dimension: Optional[int] = None) -> None:
        self.dimension = dimension
        self._records: Dict[str, VectorRecord] = {}
        self._lock = threading.Lock()

    def add(
        self,
        texts: List[str],
        embeddings: List[List[float]],
        metadatas: Optional[List[Dict[str, Any]]] = None,
        ids: Optional[List[str]] = None,
    ) -> List[str]:
        if len(texts) != len(embeddings):
            raise ValueError(f"Length mismatch: {len(texts)} texts vs {len(embeddings)} embeddings")

        generated_ids: List[str] = []
        with self._lock:
            for i, (text, emb) in enumerate(zip(texts, embeddings)):
                rec_id = ids[i] if ids and i < len(ids) else uuid.uuid4().hex[:12]
                meta = metadatas[i] if metadatas and i < len(metadatas) else {}

                # Set dimension if not yet established
                if self.dimension is None and emb:
                    self.dimension = len(emb)

                self._records[rec_id] = VectorRecord(
                    id=rec_id,
                    text=text,
                    embedding=list(emb),
                    metadata=dict(meta),
                )
                generated_ids.append(rec_id)

        return generated_ids

    def search(
        self,
        query_embedding: List[float],
        top_k: int = 5,
        filter_dict: Optional[Dict[str, Any]] = None,
    ) -> List[SearchResult]:
        with self._lock:
            if not self._records:
                return []

            candidate_records = [
                rec for rec in self._records.values()
                if evaluate_filter(rec.metadata, filter_dict)
            ]

            if not candidate_records:
                return []

            # Compute similarities
            q_vec = np.asarray(query_embedding, dtype=np.float32) if HAS_NUMPY else None
            q_norm = float(np.linalg.norm(q_vec)) if (HAS_NUMPY and q_vec is not None) else math.sqrt(sum(x * x for x in query_embedding))

            scored_results: List[SearchResult] = []

            if HAS_NUMPY and q_norm > 0:
                doc_embs = np.asarray([r.embedding for r in candidate_records], dtype=np.float32)
                doc_norms = np.linalg.norm(doc_embs, axis=1)
                doc_norms = np.where(doc_norms == 0.0, 1e-12, doc_norms)
                sims = np.dot(doc_embs, q_vec) / (doc_norms * q_norm)

                for r, sim in zip(candidate_records, sims):
                    # Clamp between 0.0 and 1.0 for normalized scores
                    norm_score = float(max(0.0, min(1.0, (float(sim) + 1.0) / 2.0)))
                    scored_results.append(
                        SearchResult(
                            id=r.id,
                            text=r.text,
                            score=norm_score,
                            metadata=r.metadata,
                            distance=float(1.0 - sim),
                            embedding=r.embedding,
                        )
                    )
            else:
                for r in candidate_records:
                    # Pure python dot product
                    dot = sum(x * y for x, y in zip(query_embedding, r.embedding))
                    r_norm = math.sqrt(sum(x * x for x in r.embedding))
                    sim = dot / (q_norm * r_norm) if (q_norm * r_norm) > 0 else 0.0
                    norm_score = max(0.0, min(1.0, (sim + 1.0) / 2.0))
                    scored_results.append(
                        SearchResult(
                            id=r.id,
                            text=r.text,
                            score=norm_score,
                            metadata=r.metadata,
                            distance=1.0 - sim,
                            embedding=r.embedding,
                        )
                    )

            # Sort descending by score
            scored_results.sort(key=lambda x: x.score, reverse=True)
            return scored_results[:top_k]

    def delete(self, ids: List[str]) -> bool:
        with self._lock:
            deleted_any = False
            for rec_id in ids:
                if rec_id in self._records:
                    del self._records[rec_id]
                    deleted_any = True
            return deleted_any

    def get(self, id: str) -> Optional[SearchResult]:
        with self._lock:
            rec = self._records.get(id)
            if rec is None:
                return None
            return SearchResult(
                id=rec.id,
                text=rec.text,
                score=1.0,
                metadata=rec.metadata,
                embedding=rec.embedding,
            )

    def count(self) -> int:
        with self._lock:
            return len(self._records)

    def clear(self) -> None:
        with self._lock:
            self._records.clear()

    def save(self, path: Union[str, Path]) -> None:
        save_path = Path(path)
        save_path.parent.mkdir(parents=True, exist_ok=True)

        with self._lock:
            data = {
                "dimension": self.dimension,
                "records": [asdict(r) for r in self._records.values()],
            }
            # Save JSON
            json_file = save_path if save_path.suffix == ".json" else save_path.with_suffix(".json")
            with open(json_file, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            logger.info("Saved %d records to %s", len(self._records), json_file)

    def load(self, path: Union[str, Path]) -> None:
        load_path = Path(path)
        json_file = load_path if load_path.suffix == ".json" else load_path.with_suffix(".json")
        if not json_file.exists():
            raise FileNotFoundError(f"Store file not found: {json_file}")

        with open(json_file, "r", encoding="utf-8") as f:
            data = json.load(f)

        with self._lock:
            self._records.clear()
            self.dimension = data.get("dimension")
            for rec_data in data.get("records", []):
                rec = VectorRecord(
                    id=rec_data["id"],
                    text=rec_data["text"],
                    embedding=rec_data["embedding"],
                    metadata=rec_data.get("metadata", {}),
                )
                self._records[rec.id] = rec
            logger.info("Loaded %d records from %s", len(self._records), json_file)


# -----------------------------------------------------------------------------
# FAISS Vector Store (Primary Implementation)
# -----------------------------------------------------------------------------

class FAISSVectorStore(BaseVectorStore):
    """
    Primary FAISS vector store using IndexFlatIP (Inner Product) for cosine similarity.
    Maintains index synchronization, metadata filtering, and disk persistence.
    """

    def __init__(
        self,
        dimension: int = 384,
        metric: str = "cosine",
    ) -> None:
        if not HAS_FAISS:
            raise ImportError(
                "FAISS is not installed. Install via 'pip install faiss-cpu' or 'pip install faiss-gpu'."
            )

        self.dimension = dimension
        self.metric = metric.lower()
        self._lock = threading.Lock()

        # Internal store mappings
        self._records: Dict[str, VectorRecord] = {}
        self._faiss_idx_to_id: Dict[int, str] = {}
        self._id_to_faiss_idx: Dict[str, int] = {}
        self._next_faiss_idx = 0

        # Build index
        self._index = self._create_index(self.dimension)

    def _create_index(self, dim: int) -> Any:
        """Create FAISS IndexFlatIP (for normalized vectors) or IndexFlatL2."""
        if self.metric == "cosine" or self.metric == "inner_product":
            return faiss.IndexFlatIP(dim)
        else:
            return faiss.IndexFlatL2(dim)

    def _normalize_vectors(self, vectors: np.ndarray) -> np.ndarray:
        """L2 normalize vectors for cosine inner product."""
        norms = np.linalg.norm(vectors, axis=1, keepdims=True)
        norms = np.where(norms == 0.0, 1e-12, norms)
        return (vectors / norms).astype(np.float32)

    def add(
        self,
        texts: List[str],
        embeddings: List[List[float]],
        metadatas: Optional[List[Dict[str, Any]]] = None,
        ids: Optional[List[str]] = None,
    ) -> List[str]:
        if len(texts) != len(embeddings):
            raise ValueError(f"Length mismatch: {len(texts)} texts vs {len(embeddings)} embeddings")
        if not texts:
            return []

        generated_ids: List[str] = []
        vecs_to_add: List[List[float]] = []

        with self._lock:
            for i, (text, emb) in enumerate(zip(texts, embeddings)):
                rec_id = ids[i] if ids and i < len(ids) else uuid.uuid4().hex[:12]
                meta = metadatas[i] if metadatas and i < len(metadatas) else {}

                rec = VectorRecord(id=rec_id, text=text, embedding=list(emb), metadata=dict(meta))
                self._records[rec_id] = rec

                faiss_idx = self._next_faiss_idx
                self._next_faiss_idx += 1
                self._faiss_idx_to_id[faiss_idx] = rec_id
                self._id_to_faiss_idx[rec_id] = faiss_idx

                generated_ids.append(rec_id)
                vecs_to_add.append(emb)

            # Convert to numpy array and add to FAISS
            arr = np.asarray(vecs_to_add, dtype=np.float32)
            if self.metric == "cosine":
                arr = self._normalize_vectors(arr)
            self._index.add(arr)

        return generated_ids

    def search(
        self,
        query_embedding: List[float],
        top_k: int = 5,
        filter_dict: Optional[Dict[str, Any]] = None,
    ) -> List[SearchResult]:
        with self._lock:
            total_count = self._index.ntotal
            if total_count == 0:
                return []

            q_arr = np.asarray([query_embedding], dtype=np.float32)
            if self.metric == "cosine":
                q_arr = self._normalize_vectors(q_arr)

            # Oversample if filtering to ensure sufficient candidates
            oversample = min(total_count, top_k * 5 if filter_dict else top_k)
            distances, indices = self._index.search(q_arr, oversample)

            results: List[SearchResult] = []
            for dist, idx in zip(distances[0], indices[0]):
                if idx == -1 or idx not in self._faiss_idx_to_id:
                    continue

                rec_id = self._faiss_idx_to_id[idx]
                rec = self._records.get(rec_id)
                if not rec:
                    continue

                if not evaluate_filter(rec.metadata, filter_dict):
                    continue

                # Normalize score to [0.0, 1.0]
                if self.metric == "cosine":
                    # Inner product of unit vectors is in [-1.0, 1.0]
                    norm_score = float(max(0.0, min(1.0, (dist + 1.0) / 2.0)))
                else:
                    # L2 distance
                    norm_score = float(1.0 / (1.0 + max(0.0, dist)))

                results.append(
                    SearchResult(
                        id=rec.id,
                        text=rec.text,
                        score=norm_score,
                        metadata=rec.metadata,
                        distance=float(dist),
                        embedding=rec.embedding,
                    )
                )

                if len(results) >= top_k:
                    break

            return results

    def delete(self, ids: List[str]) -> bool:
        """Delete records by ID and rebuild index."""
        with self._lock:
            to_remove = set(ids)
            remaining_records = [r for r_id, r in self._records.items() if r_id not in to_remove]

            if len(remaining_records) == len(self._records):
                return False

            # Clear and rebuild
            self._records.clear()
            self._faiss_idx_to_id.clear()
            self._id_to_faiss_idx.clear()
            self._next_faiss_idx = 0
            self._index = self._create_index(self.dimension)

            if remaining_records:
                texts = [r.text for r in remaining_records]
                embeddings = [r.embedding for r in remaining_records]
                metas = [r.metadata for r in remaining_records]
                rec_ids = [r.id for r in remaining_records]
                self._lock.release()
                try:
                    self.add(texts, embeddings, metas, rec_ids)
                finally:
                    self._lock.acquire()

            return True

    def get(self, id: str) -> Optional[SearchResult]:
        with self._lock:
            rec = self._records.get(id)
            if not rec:
                return None
            return SearchResult(
                id=rec.id,
                text=rec.text,
                score=1.0,
                metadata=rec.metadata,
                embedding=rec.embedding,
            )

    def count(self) -> int:
        with self._lock:
            return self._index.ntotal

    def clear(self) -> None:
        with self._lock:
            self._records.clear()
            self._faiss_idx_to_id.clear()
            self._id_to_faiss_idx.clear()
            self._next_faiss_idx = 0
            self._index = self._create_index(self.dimension)

    def save(self, path: Union[str, Path]) -> None:
        save_dir = Path(path)
        if save_dir.suffix:
            save_dir = save_dir.parent / save_dir.stem
        save_dir.mkdir(parents=True, exist_ok=True)

        with self._lock:
            # Save FAISS binary index
            index_file = save_dir / "index.faiss"
            faiss.write_index(self._index, str(index_file))

            # Save metadata and records mapping
            meta_file = save_dir / "records.json"
            data = {
                "dimension": self.dimension,
                "metric": self.metric,
                "next_idx": self._next_faiss_idx,
                "records": [asdict(r) for r in self._records.values()],
                "idx_map": {str(k): v for k, v in self._faiss_idx_to_id.items()},
            }
            with open(meta_file, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)

            logger.info("Saved FAISS index (%d records) to %s", len(self._records), save_dir)

    def load(self, path: Union[str, Path]) -> None:
        load_dir = Path(path)
        if load_dir.suffix:
            load_dir = load_dir.parent / load_dir.stem

        index_file = load_dir / "index.faiss"
        meta_file = load_dir / "records.json"

        if not index_file.exists() or not meta_file.exists():
            raise FileNotFoundError(f"FAISS index components missing in {load_dir}")

        with open(meta_file, "r", encoding="utf-8") as f:
            data = json.load(f)

        with self._lock:
            self._index = faiss.read_index(str(index_file))
            self.dimension = data["dimension"]
            self.metric = data["metric"]
            self._next_faiss_idx = data["next_idx"]

            self._records.clear()
            self._faiss_idx_to_id.clear()
            self._id_to_faiss_idx.clear()

            for rec_data in data["records"]:
                r = VectorRecord(
                    id=rec_data["id"],
                    text=rec_data["text"],
                    embedding=rec_data["embedding"],
                    metadata=rec_data.get("metadata", {}),
                )
                self._records[r.id] = r

            for str_k, r_id in data.get("idx_map", {}).items():
                int_k = int(str_k)
                self._faiss_idx_to_id[int_k] = r_id
                self._id_to_faiss_idx[r_id] = int_k

            logger.info("Loaded FAISS index (%d records) from %s", len(self._records), load_dir)


# -----------------------------------------------------------------------------
# ChromaDB Vector Store (Alternative Implementation)
# -----------------------------------------------------------------------------

class ChromaVectorStore(BaseVectorStore):
    """
    Alternative vector store implementation powered by ChromaDB.
    """

    def __init__(
        self,
        collection_name: str = "ai_platform_docs",
        persist_directory: Optional[str] = None,
    ) -> None:
        if not HAS_CHROMADB:
            raise ImportError("ChromaDB is not installed. Install via 'pip install chromadb'.")

        self.collection_name = collection_name
        self.persist_directory = persist_directory

        if persist_directory:
            Path(persist_directory).mkdir(parents=True, exist_ok=True)
            self._client = chromadb.PersistentClient(path=persist_directory)
        else:
            self._client = chromadb.EphemeralClient()

        self._collection = self._client.get_or_create_collection(
            name=collection_name,
            metadata={"hnsw:space": "cosine"},
        )

    def add(
        self,
        texts: List[str],
        embeddings: List[List[float]],
        metadatas: Optional[List[Dict[str, Any]]] = None,
        ids: Optional[List[str]] = None,
    ) -> List[str]:
        if len(texts) != len(embeddings):
            raise ValueError(f"Length mismatch: {len(texts)} texts vs {len(embeddings)} embeddings")
        if not texts:
            return []

        clean_ids = [ids[i] if ids and i < len(ids) else uuid.uuid4().hex[:12] for i in range(len(texts))]
        clean_metas = [metadatas[i] if metadatas and i < len(metadatas) else {} for i in range(len(texts))]

        # Flatten nested structures for ChromaDB compatibility
        sanitized_metas: List[Dict[str, Any]] = []
        for m in clean_metas:
            sm: Dict[str, Any] = {}
            for k, v in m.items():
                if isinstance(v, (str, int, float, bool)):
                    sm[k] = v
                else:
                    sm[k] = json.dumps(v)
            sanitized_metas.append(sm)

        self._collection.upsert(
            ids=clean_ids,
            embeddings=embeddings,
            documents=texts,
            metadatas=sanitized_metas,
        )
        return clean_ids

    def search(
        self,
        query_embedding: List[float],
        top_k: int = 5,
        filter_dict: Optional[Dict[str, Any]] = None,
    ) -> List[SearchResult]:
        where_clause: Optional[Dict[str, Any]] = None
        if filter_dict:
            # Simple conversion for standard equality
            where_items = []
            for k, v in filter_dict.items():
                if isinstance(v, (str, int, float, bool)):
                    where_items.append({k: {"$eq": v}})
            if len(where_items) == 1:
                where_clause = where_items[0]
            elif len(where_items) > 1:
                where_clause = {"$and": where_items}

        res = self._collection.query(
            query_embeddings=[query_embedding],
            n_results=top_k,
            where=where_clause,
            include=["documents", "metadatas", "distances", "embeddings"],
        )

        results: List[SearchResult] = []
        ids = res.get("ids", [[]])[0]
        docs = res.get("documents", [[]])[0]
        metas = res.get("metadatas", [[]])[0]
        distances = res.get("distances", [[]])[0]
        embeddings = res.get("embeddings", [[]])[0] if res.get("embeddings") else [None] * len(ids)

        for i in range(len(ids)):
            dist = distances[i] if i < len(distances) else 0.0
            # Cosine distance in Chroma is 1 - cosine_similarity (range 0 to 2)
            score = max(0.0, min(1.0, 1.0 - (dist / 2.0)))
            raw_meta = metas[i] if i < len(metas) else {}
            # Unpack JSON strings if any
            final_meta: Dict[str, Any] = {}
            for k, v in raw_meta.items():
                if isinstance(v, str) and (v.startswith("{") or v.startswith("[")):
                    try:
                        final_meta[k] = json.loads(v)
                        continue
                    except Exception:
                        pass
                final_meta[k] = v

            results.append(
                SearchResult(
                    id=ids[i],
                    text=docs[i],
                    score=score,
                    metadata=final_meta,
                    distance=dist,
                    embedding=embeddings[i],
                )
            )

        return results

    def delete(self, ids: List[str]) -> bool:
        try:
            self._collection.delete(ids=ids)
            return True
        except Exception as e:
            logger.warning("ChromaDB delete failed: %s", e)
            return False

    def get(self, id: str) -> Optional[SearchResult]:
        res = self._collection.get(ids=[id], include=["documents", "metadatas", "embeddings"])
        ids = res.get("ids", [])
        if not ids:
            return None
        doc = res.get("documents", [""])[0]
        meta = res.get("metadatas", [{}])[0]
        emb = res.get("embeddings", [None])[0] if res.get("embeddings") else None
        return SearchResult(id=ids[0], text=doc, score=1.0, metadata=meta, embedding=emb)

    def count(self) -> int:
        return self._collection.count()

    def clear(self) -> None:
        self._client.delete_collection(self.collection_name)
        self._collection = self._client.create_collection(
            name=self.collection_name, metadata={"hnsw:space": "cosine"}
        )

    def save(self, path: Union[str, Path]) -> None:
        # ChromaDB PersistentClient persists automatically to persist_directory
        logger.info("ChromaDB automatically persists data to %s", self.persist_directory or path)

    def load(self, path: Union[str, Path]) -> None:
        self.persist_directory = str(path)
        self._client = chromadb.PersistentClient(path=self.persist_directory)
        self._collection = self._client.get_or_create_collection(
            name=self.collection_name, metadata={"hnsw:space": "cosine"}
        )


# -----------------------------------------------------------------------------
# Unified VectorStore (Primary / Alt / Fallback Factory)
# -----------------------------------------------------------------------------

class VectorStore(BaseVectorStore):
    """
    Unified entry point for Vector Storage:
    - Primary: FAISS (fastest, lightweight memory index)
    - Alt: ChromaDB (embedded document database)
    - Fallback: Pure NumPy vector store (zero binary dependencies)
    """

    def __init__(
        self,
        backend: str = "auto",
        dimension: int = 384,
        persist_path: Optional[Union[str, Path]] = None,
        collection_name: str = "ai_platform_docs",
        metric: str = "cosine",
    ) -> None:
        self.backend_choice = backend.lower().strip()
        self.dimension = dimension
        self.persist_path = persist_path
        self.collection_name = collection_name
        self.metric = metric

        # Select concrete backend
        self._store = self._init_backend()

    def _init_backend(self) -> BaseVectorStore:
        """Resolve and instantiate the chosen or auto-detected store backend."""
        choice = self.backend_choice

        if choice == "faiss":
            if not HAS_FAISS:
                logger.warning("FAISS requested but not installed. Falling back to NumpyVectorStore.")
                return NumpyVectorStore(dimension=self.dimension)
            return FAISSVectorStore(dimension=self.dimension, metric=self.metric)

        elif choice == "chroma" or choice == "chromadb":
            if not HAS_CHROMADB:
                logger.warning("ChromaDB requested but not installed. Falling back to NumpyVectorStore.")
                return NumpyVectorStore(dimension=self.dimension)
            p_dir = str(self.persist_path) if self.persist_path else None
            return ChromaVectorStore(collection_name=self.collection_name, persist_directory=p_dir)

        elif choice == "numpy":
            return NumpyVectorStore(dimension=self.dimension)

        elif choice == "auto":
            # 1. Try FAISS
            if HAS_FAISS:
                logger.debug("Auto-selected FAISS backend as primary.")
                return FAISSVectorStore(dimension=self.dimension, metric=self.metric)
            # 2. Try ChromaDB
            elif HAS_CHROMADB:
                logger.debug("Auto-selected ChromaDB backend as secondary.")
                p_dir = str(self.persist_path) if self.persist_path else None
                return ChromaVectorStore(collection_name=self.collection_name, persist_directory=p_dir)
            # 3. Fallback to Numpy
            else:
                logger.debug("Auto-selected NumPy in-memory vector store as fallback.")
                return NumpyVectorStore(dimension=self.dimension)

        else:
            raise ValueError(f"Unknown vector store backend: '{self.backend_choice}'. Supported: 'auto', 'faiss', 'chroma', 'numpy'")

    @property
    def backend_name(self) -> str:
        """Return the name of the active concrete store backend."""
        return self._store.__class__.__name__

    # -------------------------------------------------------------------------
    # Delegated BaseVectorStore API
    # -------------------------------------------------------------------------

    def add(
        self,
        texts: List[str],
        embeddings: List[List[float]],
        metadatas: Optional[List[Dict[str, Any]]] = None,
        ids: Optional[List[str]] = None,
    ) -> List[str]:
        return self._store.add(texts, embeddings, metadatas=metadatas, ids=ids)

    def search(
        self,
        query_embedding: List[float],
        top_k: int = 5,
        filter_dict: Optional[Dict[str, Any]] = None,
    ) -> List[SearchResult]:
        return self._store.search(query_embedding, top_k=top_k, filter_dict=filter_dict)

    def delete(self, ids: List[str]) -> bool:
        return self._store.delete(ids)

    def get(self, id: str) -> Optional[SearchResult]:
        return self._store.get(id)

    def count(self) -> int:
        return self._store.count()

    def clear(self) -> None:
        self._store.clear()

    def save(self, path: Optional[Union[str, Path]] = None) -> None:
        target_path = path or self.persist_path
        if not target_path:
            raise ValueError("No persistence path provided for save()")
        self._store.save(target_path)

    def load(self, path: Union[str, Path]) -> None:
        self._store.load(path)


__all__ = [
    "SearchResult",
    "VectorRecord",
    "BaseVectorStore",
    "FAISSVectorStore",
    "ChromaVectorStore",
    "NumpyVectorStore",
    "VectorStore",
    "evaluate_filter",
]
