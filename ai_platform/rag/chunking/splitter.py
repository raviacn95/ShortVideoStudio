"""
Recursive and Token-Aware Text Splitter for AI Platform.

Provides chunking capabilities with:
- Recursive hierarchical splitting (paragraphs -> sentences -> clauses -> words)
- Token-aware chunk sizing (tiktoken with robust heuristic fallback)
- Configurable chunk overlap with sliding-window boundary management
- Sentence-boundary awareness with abbreviation preservation
- Markdown-aware structure preservation (headers, code blocks, tables, lists)
- Rich metadata preservation (offsets, indices, header paths, token counts)
"""

from __future__ import annotations

from dataclasses import dataclass, field
import hashlib
import logging
import re
from typing import Any, Callable, Dict, List, Optional, Pattern, Sequence, Set, Tuple, Union
import uuid

logger = logging.getLogger("ai_platform.rag.chunking.splitter")

# -----------------------------------------------------------------------------
# Optional tiktoken import with graceful fallback
# -----------------------------------------------------------------------------

try:
    import tiktoken
    HAS_TIKTOKEN = True
except ImportError:
    HAS_TIKTOKEN = False
    tiktoken = None  # type: ignore


# -----------------------------------------------------------------------------
# Chunk Dataclass
# -----------------------------------------------------------------------------

@dataclass
class TextChunk:
    """Represents a chunk of split text with associated metadata."""

    text: str
    metadata: Dict[str, Any] = field(default_factory=dict)
    chunk_id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])

    @property
    def token_count(self) -> int:
        """Token count recorded in metadata or estimated dynamically."""
        if "token_count" in self.metadata:
            return int(self.metadata["token_count"])
        return estimate_tokens(self.text)

    @property
    def char_length(self) -> int:
        return len(self.text)

    def to_dict(self) -> Dict[str, Any]:
        """Convert chunk to standard dictionary."""
        return {
            "chunk_id": self.chunk_id,
            "text": self.text,
            "metadata": self.metadata,
            "token_count": self.token_count,
            "char_length": self.char_length,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "TextChunk":
        return cls(
            text=data.get("text", ""),
            metadata=data.get("metadata", {}),
            chunk_id=data.get("chunk_id", uuid.uuid4().hex[:12]),
        )

    def __str__(self) -> str:
        return self.text

    def __len__(self) -> int:
        return len(self.text)


# -----------------------------------------------------------------------------
# Token Counting & Estimation Helpers
# -----------------------------------------------------------------------------

_TOKENIZER_CACHE: Dict[str, Any] = {}


def get_tokenizer(encoding_name: str = "cl100k_base") -> Any:
    """Retrieve cached tiktoken encoder if available."""
    if not HAS_TIKTOKEN:
        return None
    if encoding_name not in _TOKENIZER_CACHE:
        try:
            _TOKENIZER_CACHE[encoding_name] = tiktoken.get_encoding(encoding_name)
        except Exception:
            try:
                _TOKENIZER_CACHE[encoding_name] = tiktoken.encoding_for_model("gpt-4o")
            except Exception:
                return None
    return _TOKENIZER_CACHE.get(encoding_name)


def count_tokens(text: str, encoding_name: str = "cl100k_base") -> int:
    """
    Count tokens using tiktoken when available, or fall back to high-accuracy estimation.
    """
    if not text:
        return 0
    enc = get_tokenizer(encoding_name)
    if enc is not None:
        try:
            return len(enc.encode(text, disallowed_special=()))
        except Exception:
            pass
    return estimate_tokens(text)


def estimate_tokens(text: str) -> int:
    """
    Fast rule-of-thumb token estimator for English/multilingual text:
    - Splits on whitespace and punctuation tokens
    - Uses 1.3 tokens per word heuristic or length/3.8 chars
    """
    if not text:
        return 0
    words = re.findall(r"\w+|[^\w\s]", text, re.UNICODE)
    word_count = len(words)
    char_estimate = max(1, int(len(text) / 3.8))
    return max(1, int((word_count * 1.25 + char_estimate) / 2))


# -----------------------------------------------------------------------------
# Sentence Boundary Detection with Abbreviation Protection
# -----------------------------------------------------------------------------

COMMON_ABBREVIATIONS: Set[str] = {
    "mr", "mrs", "ms", "dr", "prof", "sr", "jr", "vs", "etc", "fig", "e.g",
    "i.e", "al", "u.s", "u.k", "inc", "corp", "ltd", "jan", "feb", "mar",
    "apr", "jun", "jul", "aug", "sep", "oct", "nov", "dec", "no", "vol",
}

# Regex to split on sentence ends (. ! ?) followed by whitespace and capital letter
_SENTENCE_SPLIT_PATTERN: Pattern[str] = re.compile(
    r"(?<=[.!?])\s+(?=[A-Z0-9\"'(\[])"
)


def split_into_sentences(text: str) -> List[str]:
    """
    Split text into sentences while respecting common abbreviations and honorifics.
    """
    if not text or not text.strip():
        return []

    # Fast check for simple sentences
    raw_sentences = _SENTENCE_SPLIT_PATTERN.split(text.strip())
    refined: List[str] = []

    for s in raw_sentences:
        s_clean = s.strip()
        if not s_clean:
            continue
        # Verify if split was right after an abbreviation
        tokens = s_clean.split()
        if refined and len(tokens) > 0 and len(refined[-1].split()) > 0:
            last_word = re.sub(r"[^\w.]", "", refined[-1].split()[-1]).lower().rstrip(".")
            if last_word in COMMON_ABBREVIATIONS:
                # Merge back
                refined[-1] = f"{refined[-1]} {s_clean}"
                continue
        refined.append(s_clean)

    return refined if refined else [text.strip()]


# -----------------------------------------------------------------------------
# Markdown Block & Header Extraction
# -----------------------------------------------------------------------------

_HEADER_PATTERN = re.compile(r"^(#{1,6})\s+(.+)$", re.MULTILINE)
_FENCED_CODE_PATTERN = re.compile(r"(```[\s\S]*?```)")


def extract_markdown_headers(text: str) -> List[Tuple[int, str, str]]:
    """
    Extract (level, header_text, raw_line) from markdown text.
    """
    results: List[Tuple[int, str, str]] = []
    for match in _HEADER_PATTERN.finditer(text):
        level = len(match.group(1))
        title = match.group(2).strip()
        results.append((level, title, match.group(0)))
    return results


# -----------------------------------------------------------------------------
# Recursive Text Splitter
# -----------------------------------------------------------------------------

class RecursiveTextSplitter:
    """
    Recursively splits text into chunks using hierarchical separators,
    respecting token boundaries, sentence boundaries, markdown structure,
    and preserving metadata.
    """

    DEFAULT_SEPARATORS: List[str] = [
        "\n\n",
        "\n",
        ". ",
        "? ",
        "! ",
        "; ",
        ", ",
        " ",
        "",
    ]

    MARKDOWN_SEPARATORS: List[str] = [
        "\n\n# ",
        "\n\n## ",
        "\n\n### ",
        "\n\n#### ",
        "```",
        "\n\n",
        "\n",
        ". ",
        "? ",
        "! ",
        "; ",
        " ",
        "",
    ]

    def __init__(
        self,
        chunk_size: int = 500,
        chunk_overlap: int = 50,
        token_aware: bool = True,
        markdown_aware: bool = True,
        separators: Optional[List[str]] = None,
        length_function: Optional[Callable[[str], int]] = None,
        keep_separator: bool = True,
        strip_whitespace: bool = True,
        encoding_name: str = "cl100k_base",
    ) -> None:
        if chunk_overlap >= chunk_size:
            raise ValueError(
                f"chunk_overlap ({chunk_overlap}) must be strictly less than chunk_size ({chunk_size})"
            )

        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self.token_aware = token_aware
        self.markdown_aware = markdown_aware
        self.keep_separator = keep_separator
        self.strip_whitespace = strip_whitespace
        self.encoding_name = encoding_name

        if length_function is not None:
            self._length_func = length_function
        elif token_aware:
            self._length_func = lambda t: count_tokens(t, encoding_name=self.encoding_name)
        else:
            self._length_func = len

        if separators is not None:
            self.separators = list(separators)
        elif markdown_aware:
            self.separators = list(self.MARKDOWN_SEPARATORS)
        else:
            self.separators = list(self.DEFAULT_SEPARATORS)

    def _split_text_with_separator(self, text: str, separator: str) -> List[str]:
        """Split text by separator with optional separator retention."""
        if not separator:
            return list(text)

        if separator == "```":
            # Treat code fences carefully
            parts = _FENCED_CODE_PATTERN.split(text)
            return [p for p in parts if p]

        if not self.keep_separator:
            return [p for p in text.split(separator) if p]

        # Keep separator attached to the preceding or following segment
        pattern = f"({re.escape(separator)})"
        splits = re.split(pattern, text)
        result: List[str] = []
        for i in range(0, len(splits), 2):
            segment = splits[i]
            if i + 1 < len(splits):
                segment += splits[i + 1]
            if segment:
                result.append(segment)
        return result

    def _recursive_split(self, text: str, separators: List[str]) -> List[str]:
        """Recursively split text using the list of separators."""
        final_chunks: List[str] = []

        # Find the first separator present in the text
        separator = separators[-1]
        remaining_separators: List[str] = []

        for i, sep in enumerate(separators):
            if sep == "":
                separator = sep
                break
            if sep in text:
                separator = sep
                remaining_separators = separators[i + 1 :]
                break

        splits = self._split_text_with_separator(text, separator)

        # Process each piece: if too large, split deeper; else collect
        good_splits: List[str] = []
        for s in splits:
            if self._length_func(s) < self.chunk_size:
                good_splits.append(s)
            else:
                if remaining_separators:
                    other_splits = self._recursive_split(s, remaining_separators)
                    good_splits.extend(other_splits)
                else:
                    # No more separators, force character-level slicing
                    good_splits.extend(self._hard_slice(s))

        # Merge pieces into chunks up to chunk_size while maintaining chunk_overlap
        return self._merge_splits(good_splits, separator)

    def _hard_slice(self, text: str) -> List[str]:
        """Force slice string that cannot be split by any standard separator."""
        chunks: List[str] = []
        start = 0
        step = max(1, self.chunk_size - self.chunk_overlap)
        while start < len(text):
            chunk = text[start : start + self.chunk_size]
            chunks.append(chunk)
            start += step
        return chunks

    def _merge_splits(self, splits: List[str], separator: str) -> List[str]:
        """
        Merge small splits into chunks respecting chunk_size and chunk_overlap.
        """
        docs: List[str] = []
        current_doc: List[str] = []
        total_len = 0

        for piece in splits:
            piece_len = self._length_func(piece)
            if total_len + piece_len > self.chunk_size:
                if total_len > 0:
                    merged = "".join(current_doc)
                    if self.strip_whitespace:
                        merged = merged.strip()
                    if merged:
                        docs.append(merged)

                    # Backtrack to maintain overlap
                    while total_len > self.chunk_overlap and len(current_doc) > 1:
                        popped = current_doc.pop(0)
                        total_len -= self._length_func(popped)

                current_doc.append(piece)
                total_len = sum(self._length_func(p) for p in current_doc)
            else:
                current_doc.append(piece)
                total_len += piece_len

        if current_doc:
            merged = "".join(current_doc)
            if self.strip_whitespace:
                merged = merged.strip()
            if merged:
                docs.append(merged)

        return docs

    def _track_markdown_headers(self, full_text: str, chunk_text: str) -> Dict[str, str]:
        """Find the active markdown header path for a given chunk."""
        pos = full_text.find(chunk_text)
        if pos == -1:
            return {}

        prefix = full_text[: pos + len(chunk_text)]
        headers: Dict[str, str] = {}
        last_levels: Dict[int, str] = {}

        for match in _HEADER_PATTERN.finditer(prefix):
            lvl = len(match.group(1))
            title = match.group(2).strip()
            # Clear deeper levels
            for deeper in list(last_levels.keys()):
                if deeper >= lvl:
                    del last_levels[deeper]
            last_levels[lvl] = title

        for lvl, title in sorted(last_levels.items()):
            headers[f"h{lvl}"] = title

        return headers

    def split_text(
        self, text: str, metadata: Optional[Dict[str, Any]] = None
    ) -> List[TextChunk]:
        """
        Split a single text string into a list of TextChunk objects with preserved metadata.

        Args:
            text: Input document text
            metadata: Base metadata dictionary to attach to every chunk

        Returns:
            List of TextChunk instances
        """
        if not text or not text.strip():
            return []

        base_meta = dict(metadata or {})
        raw_chunks = self._recursive_split(text, self.separators)

        chunks: List[TextChunk] = []
        current_char_offset = 0
        total_chunks = len(raw_chunks)

        for idx, chunk_str in enumerate(raw_chunks):
            if not chunk_str:
                continue

            # Calculate character offsets in source text
            start_pos = text.find(chunk_str, current_char_offset)
            if start_pos == -1:
                start_pos = text.find(chunk_str)
            if start_pos != -1:
                end_pos = start_pos + len(chunk_str)
                # Advance current_char_offset past the start of the current chunk
                current_char_offset = start_pos + 1
            else:
                start_pos = current_char_offset
                end_pos = start_pos + len(chunk_str)
                current_char_offset = end_pos

            # Metadata enrichment
            chunk_meta = dict(base_meta)
            chunk_meta["chunk_index"] = idx
            chunk_meta["total_chunks"] = total_chunks
            chunk_meta["start_char"] = start_pos
            chunk_meta["end_char"] = end_pos
            chunk_meta["token_count"] = count_tokens(chunk_str, self.encoding_name)

            if self.markdown_aware:
                hdrs = self._track_markdown_headers(text, chunk_str)
                if hdrs:
                    chunk_meta["headers"] = hdrs
                    chunk_meta["header_path"] = " > ".join(hdrs.values())

            # Deterministic ID based on source and index if available
            source = chunk_meta.get("source", "doc")
            chunk_hash = hashlib.sha1(f"{source}_{idx}_{start_pos}_{chunk_str[:20]}".encode("utf-8")).hexdigest()[:12]

            chunks.append(TextChunk(text=chunk_str, metadata=chunk_meta, chunk_id=chunk_hash))

        return chunks

    def split_documents(
        self, documents: Sequence[Union[str, Dict[str, Any], TextChunk]]
    ) -> List[TextChunk]:
        """
        Split a sequence of documents (strings, dicts, or existing chunks).
        """
        all_chunks: List[TextChunk] = []
        for doc in documents:
            if isinstance(doc, str):
                all_chunks.extend(self.split_text(doc))
            elif isinstance(doc, dict):
                text = doc.get("text") or doc.get("content") or ""
                meta = doc.get("metadata") or {k: v for k, v in doc.items() if k not in ("text", "content")}
                all_chunks.extend(self.split_text(text, metadata=meta))
            elif isinstance(doc, TextChunk):
                all_chunks.extend(self.split_text(doc.text, metadata=doc.metadata))
            else:
                all_chunks.extend(self.split_text(str(doc)))
        return all_chunks

    def create_chunks(
        self, text: str, metadata: Optional[Dict[str, Any]] = None
    ) -> List[TextChunk]:
        """Alias for split_text."""
        return self.split_text(text, metadata=metadata)


# -----------------------------------------------------------------------------
# Markdown Specialized Splitter
# -----------------------------------------------------------------------------

class MarkdownTextSplitter(RecursiveTextSplitter):
    """Specialized RecursiveTextSplitter pre-configured for Markdown documents."""

    def __init__(
        self,
        chunk_size: int = 500,
        chunk_overlap: int = 50,
        token_aware: bool = True,
        **kwargs: Any,
    ) -> None:
        super().__init__(
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            token_aware=token_aware,
            markdown_aware=True,
            separators=RecursiveTextSplitter.MARKDOWN_SEPARATORS,
            **kwargs,
        )


__all__ = [
    "TextChunk",
    "RecursiveTextSplitter",
    "MarkdownTextSplitter",
    "count_tokens",
    "estimate_tokens",
    "split_into_sentences",
    "extract_markdown_headers",
]
