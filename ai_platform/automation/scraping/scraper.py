"""High-Performance Web Scraping and Content Extraction Engine for AI Platform.

Provides a unified scraping framework supporting:
- Resilient HTML parsing via BeautifulSoup4 with automatic parser fallback (lxml -> html.parser -> html5lib)
- Fluent CSS selector queries, attribute extraction, structured table parsing, and JSON-LD extraction
- Advanced JSON / REST API parsing with dot-notation path navigation and dictionary flattening
- Domain-aware rate limiting with jitter, exponential backoff retries, and robots.txt compliance
- Versatile pagination runner (next button selectors, URL patterns, query params, and JSON cursor tokens)
- RFC 4180 compliant CSV export, pretty JSON, streaming JSONL, and pandas DataFrame integration
- Dual synchronous and asynchronous execution engines
"""

from __future__ import annotations

import asyncio
import csv
import datetime
import io
import json
import logging
import math
import os
import random
import re
import time
import urllib.parse
import urllib.robotparser
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import (
    Any,
    AsyncGenerator,
    Callable,
    Dict,
    Generator,
    Iterable,
    List,
    Mapping,
    Optional,
    Pattern,
    Sequence,
    Set,
    Tuple,
    TypeVar,
    Union,
)

# ---------------------------------------------------------------------------
# Logging Setup
# ---------------------------------------------------------------------------
try:
    from ai_platform.common.logging.logger import get_logger

    logger = get_logger(__name__)
except ImportError:
    logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Optional Third-Party Imports
# ---------------------------------------------------------------------------
try:
    import bs4
    from bs4 import BeautifulSoup, Comment, NavigableString, Tag

    BS4_AVAILABLE = True
except ImportError:
    BS4_AVAILABLE = False
    BeautifulSoup = None  # type: ignore
    Tag = None  # type: ignore
    NavigableString = None  # type: ignore
    Comment = None  # type: ignore

try:
    import httpx

    HTTPX_AVAILABLE = True
except ImportError:
    HTTPX_AVAILABLE = False
    httpx = None  # type: ignore

try:
    import requests

    REQUESTS_AVAILABLE = True
except ImportError:
    REQUESTS_AVAILABLE = False
    requests = None  # type: ignore

try:
    import aiohttp

    AIOHTTP_AVAILABLE = True
except ImportError:
    AIOHTTP_AVAILABLE = False
    aiohttp = None  # type: ignore

try:
    import pandas as pd

    PANDAS_AVAILABLE = True
except ImportError:
    PANDAS_AVAILABLE = False
    pd = None  # type: ignore

T = TypeVar("T")

# ---------------------------------------------------------------------------
# Constants & Default Configurations
# ---------------------------------------------------------------------------

DEFAULT_USER_AGENTS: List[str] = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:129.0) Gecko/20100101 Firefox/129.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.5 Safari/605.1.15",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36",
]

DEFAULT_HEADERS: Dict[str, str] = {
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
    "Accept-Encoding": "gzip, deflate, br",
    "DNT": "1",
    "Connection": "keep-alive",
    "Upgrade-Insecure-Requests": "1",
    "Sec-Fetch-Dest": "document",
    "Sec-Fetch-Mode": "navigate",
    "Sec-Fetch-Site": "none",
    "Sec-Fetch-User": "?1",
}


class PaginationStrategy(str, Enum):
    """Pagination strategy classification."""

    NEXT_BUTTON = "next_button"
    URL_PATTERN = "url_pattern"
    QUERY_PARAM = "query_param"
    JSON_CURSOR = "json_cursor"
    JSON_PAGE = "json_page"


class ParserType(str, Enum):
    """Underlying HTML parser backend for BeautifulSoup."""

    LXML = "lxml"
    HTML_PARSER = "html.parser"
    HTML5LIB = "html5lib"


# ---------------------------------------------------------------------------
# Data Models
# ---------------------------------------------------------------------------


@dataclass
class PaginationConfig:
    """Configuration options controlling scraping pagination loops."""

    strategy: PaginationStrategy = PaginationStrategy.NEXT_BUTTON
    max_pages: int = 10
    max_items: Optional[int] = None
    next_selector: Optional[str] = None
    url_pattern: Optional[str] = None
    page_param: str = "page"
    start_page: int = 1
    step: int = 1
    offset_param: Optional[str] = None
    offset_step: int = 10
    cursor_path: Optional[str] = None
    cursor_param: str = "cursor"
    stop_condition: Optional[Callable[[ScraperResponse], bool]] = None
    delay_between_pages: float = 1.0
    delay_jitter: float = 0.5


@dataclass
class ScraperConfig:
    """Global configuration settings for WebScraper engine."""

    user_agent_pool: List[str] = field(
        default_factory=lambda: list(DEFAULT_USER_AGENTS)
    )
    default_headers: Dict[str, str] = field(
        default_factory=lambda: dict(DEFAULT_HEADERS)
    )
    timeout: float = 30.0
    max_retries: int = 3
    retry_backoff_factor: float = 1.5
    rate_limit_per_domain: float = 1.0
    rate_limit_jitter: float = 0.5
    respect_robots_txt: bool = True
    follow_redirects: bool = True
    verify_ssl: bool = True
    proxy: Optional[str] = None
    preferred_parser: str = "lxml"
    cookies: Optional[Dict[str, str]] = None

    def get_random_user_agent(self) -> str:
        """Pick a randomized User-Agent from pool."""
        return (
            random.choice(self.user_agent_pool)
            if self.user_agent_pool
            else DEFAULT_USER_AGENTS[0]
        )

    def get_merged_headers(
        self, custom_headers: Optional[Dict[str, str]] = None
    ) -> Dict[str, str]:
        """Combine default headers with custom overrides and a fresh User-Agent."""
        headers = dict(self.default_headers)
        headers["User-Agent"] = self.get_random_user_agent()
        if custom_headers:
            headers.update(custom_headers)
        return headers


@dataclass
class ScraperResponse:
    """Standardized response from web scraping request."""

    url: str
    status_code: int
    headers: Dict[str, str]
    text: str
    content: bytes
    elapsed_seconds: float = 0.0
    is_json: bool = False
    json_data: Optional[Any] = None
    _document: Optional[ParsedDocument] = None

    @property
    def ok(self) -> bool:
        """Check if HTTP response was successful."""
        return 200 <= self.status_code < 400

    def document(self, parser: Optional[str] = None) -> ParsedDocument:
        """Return or lazily construct ParsedDocument from HTML."""
        if self._document is None:
            self._document = ParsedDocument(
                html=self.text, url=self.url, parser=parser
            )
        return self._document

    def json(self) -> Any:
        """Parse or return decoded JSON content."""
        if self.json_data is not None:
            return self.json_data
        try:
            self.json_data = json.loads(self.text)
            self.is_json = True
            return self.json_data
        except json.JSONDecodeError as exc:
            raise ValueError(f"Response from {self.url} is not valid JSON: {exc}")


# ---------------------------------------------------------------------------
# HTML Parsing Engine (BeautifulSoup & CSS Selectors)
# ---------------------------------------------------------------------------


class ParsedDocument:
    """High-level wrapper around BeautifulSoup providing fluent querying,
    table extraction, JSON-LD parsing, regex matching, and text sanitization.
    """

    def __init__(
        self,
        html: str,
        url: Optional[str] = None,
        parser: Optional[str] = None,
    ) -> None:
        if not BS4_AVAILABLE:
            raise ImportError(
                "beautifulsoup4 is required. Install via 'pip install beautifulsoup4'."
            )
        self.raw_html = html
        self.url = url
        self._parser = self._resolve_parser(parser or "lxml")
        self.soup: BeautifulSoup = BeautifulSoup(html, self._parser)

    @staticmethod
    def _resolve_parser(preferred: str) -> str:
        """Resolve available BeautifulSoup parser with graceful degradation."""
        preferred = preferred.lower()
        if preferred == "lxml":
            try:
                import lxml  # noqa: F401

                return "lxml"
            except ImportError:
                logger.debug(
                    "lxml not available; falling back to 'html.parser'."
                )
                return "html.parser"
        elif preferred == "html5lib":
            try:
                import html5lib  # noqa: F401

                return "html5lib"
            except ImportError:
                return "html.parser"
        return "html.parser"

    @property
    def title(self) -> str:
        """Page title string."""
        if self.soup.title and self.soup.title.string:
            return self.soup.title.string.strip()
        return ""

    def select(self, selector: str) -> List[Tag]:
        """Find all HTML elements matching CSS selector."""
        return self.soup.select(selector)

    def select_one(self, selector: str) -> Optional[Tag]:
        """Find the first HTML element matching CSS selector."""
        return self.soup.select_one(selector)

    def extract_text(
        self,
        selector: str,
        default: str = "",
        strip: bool = True,
        separator: str = " ",
    ) -> str:
        """Extract text content from the first element matching selector."""
        elem = self.select_one(selector)
        if not elem:
            return default
        txt = elem.get_text(separator=separator)
        return txt.strip() if strip else txt

    def extract_texts(
        self, selector: str, strip: bool = True, separator: str = " "
    ) -> List[str]:
        """Extract text content from all elements matching selector."""
        results: List[str] = []
        for elem in self.select(selector):
            txt = elem.get_text(separator=separator)
            results.append(txt.strip() if strip else txt)
        return results

    def extract_attribute(
        self,
        selector: str,
        attribute: str,
        default: Optional[str] = None,
    ) -> Optional[str]:
        """Extract single attribute from the first element matching selector."""
        elem = self.select_one(selector)
        if not elem or not elem.has_attr(attribute):
            return default
        val = elem[attribute]
        return " ".join(val) if isinstance(val, list) else str(val)

    def extract_attributes(
        self, selector: str, attribute: str
    ) -> List[str]:
        """Extract attribute values from all elements matching selector."""
        values: List[str] = []
        for elem in self.select(selector):
            if elem.has_attr(attribute):
                val = elem[attribute]
                values.append(
                    " ".join(val) if isinstance(val, list) else str(val)
                )
        return values

    def extract_links(
        self,
        selector: str = "a",
        base_url: Optional[str] = None,
        filter_extensions: Optional[Sequence[str]] = None,
    ) -> List[str]:
        """Extract fully qualified URLs matching selector."""
        effective_base = base_url or self.url or ""
        links: List[str] = []
        seen: Set[str] = set()

        for elem in self.select(selector):
            href = elem.get("href")
            if not href or href.startswith(
                ("javascript:", "mailto:", "tel:", "#")
            ):
                continue

            full_url = (
                urllib.parse.urljoin(effective_base, href.strip())
                if effective_base
                else href.strip()
            )

            if filter_extensions:
                path = urllib.parse.urlparse(full_url).path.lower()
                if not any(
                    path.endswith(f".{ext.lstrip('.').lower()}")
                    for ext in filter_extensions
                ):
                    continue

            if full_url not in seen:
                seen.add(full_url)
                links.append(full_url)

        return links

    def extract_images(
        self,
        selector: str = "img",
        base_url: Optional[str] = None,
    ) -> List[Dict[str, str]]:
        """Extract structured image metadata (src, alt, title)."""
        effective_base = base_url or self.url or ""
        images: List[Dict[str, str]] = []

        for elem in self.select(selector):
            src = elem.get("src") or elem.get("data-src") or elem.get("srcset")
            if not src:
                continue
            src = src.split(",")[0].split()[0]  # Take first in srcset if multi
            full_src = (
                urllib.parse.urljoin(effective_base, src.strip())
                if effective_base
                else src.strip()
            )
            images.append(
                {
                    "src": full_src,
                    "alt": elem.get("alt", "").strip(),
                    "title": elem.get("title", "").strip(),
                }
            )
        return images

    def extract_table(
        self,
        selector: str = "table",
        has_headers: bool = True,
    ) -> List[Dict[str, Any]]:
        """Extract tabular data into a structured list of dictionaries."""
        table = self.select_one(selector)
        if not table:
            return []

        rows = table.find_all("tr")
        if not rows:
            return []

        headers: List[str] = []
        data_rows: List[List[str]] = []

        if has_headers:
            header_elems = rows[0].find_all(["th", "td"])
            headers = [
                h.get_text(separator=" ").strip() or f"col_{idx}"
                for idx, h in enumerate(header_elems)
            ]
            content_rows = rows[1:]
        else:
            first_row_elems = rows[0].find_all("td")
            headers = [f"col_{idx}" for idx in range(len(first_row_elems))]
            content_rows = rows

        for row in content_rows:
            cells = row.find_all(["td", "th"])
            cell_texts = [c.get_text(separator=" ").strip() for c in cells]
            if cell_texts:
                data_rows.append(cell_texts)

        results: List[Dict[str, Any]] = []
        for r in data_rows:
            row_dict: Dict[str, Any] = {}
            for idx, col_name in enumerate(headers):
                row_dict[col_name] = r[idx] if idx < len(r) else ""
            results.append(row_dict)

        return results

    def extract_json_ld(self) -> List[Dict[str, Any]]:
        """Extract and decode all structured JSON-LD script tags."""
        data_blobs: List[Dict[str, Any]] = []
        scripts = self.soup.find_all(
            "script", type=re.compile(r"application/ld\+json", re.I)
        )

        for s in scripts:
            if not s.string:
                continue
            cleaned = s.string.strip()
            try:
                parsed = json.loads(cleaned)
                if isinstance(parsed, list):
                    data_blobs.extend(parsed)
                elif isinstance(parsed, dict):
                    # Handle @graph schemas
                    if "@graph" in parsed and isinstance(
                        parsed["@graph"], list
                    ):
                        data_blobs.extend(parsed["@graph"])
                    else:
                        data_blobs.append(parsed)
            except Exception as e:
                logger.debug(f"Failed to parse JSON-LD block: {e}")

        return data_blobs

    def extract_meta_tags(self) -> Dict[str, str]:
        """Extract document metadata tags (OpenGraph, Twitter, meta description)."""
        meta_dict: Dict[str, str] = {}
        for tag in self.soup.find_all("meta"):
            name = tag.get("name") or tag.get("property") or tag.get("http-equiv")
            content = tag.get("content")
            if name and content:
                meta_dict[name.strip()] = content.strip()
        return meta_dict

    def extract_regex(
        self,
        pattern: Union[str, Pattern],
        text: Optional[str] = None,
        group: int = 0,
    ) -> List[str]:
        """Extract matching substrings via regular expression."""
        target_text = text if text is not None else self.raw_html
        regex = (
            re.compile(pattern) if isinstance(pattern, str) else pattern
        )
        matches = regex.finditer(target_text)
        results: List[str] = []
        for m in matches:
            try:
                results.append(m.group(group))
            except IndexError:
                results.append(m.group(0))
        return results

    def clean(
        self,
        remove_tags: Sequence[str] = (
            "script",
            "style",
            "noscript",
            "svg",
            "header",
            "footer",
            "nav",
            "aside",
        ),
    ) -> ParsedDocument:
        """Return a cleaned clone of document with noise tags and comments removed."""
        new_soup = BeautifulSoup(self.raw_html, self._parser)

        # Remove HTML comments
        for comment in new_soup.find_all(
            string=lambda text: isinstance(text, Comment)
        ):
            comment.extract()

        # Remove specified noise tags
        for tag_name in remove_tags:
            for elem in new_soup.find_all(tag_name):
                elem.decompose()

        return ParsedDocument(
            html=str(new_soup), url=self.url, parser=self._parser
        )

    def get_clean_text(
        self, separator: str = " ", strip: bool = True
    ) -> str:
        """Get body text with HTML elements cleanly separated and normalized."""
        cleaned_doc = self.clean()
        body = cleaned_doc.soup.body or cleaned_doc.soup
        text = body.get_text(separator=separator)
        # Collapse multiple whitespace
        normalized = re.sub(r"\s+", " ", text)
        return normalized.strip() if strip else normalized


# ---------------------------------------------------------------------------
# JSON & API Parsing Engine (Dot Notation & Normalization)
# ---------------------------------------------------------------------------


class JsonExtractor:
    """Utilities for querying and extracting structured records from JSON / REST APIs."""

    @staticmethod
    def get_value(data: Any, path: str, default: Any = None) -> Any:
        """Retrieve nested value from JSON structure using dot and index notation.

        Examples:
            get_value(data, "users[0].name")
            get_value(data, "response.results[*].id")
            get_value(data, "meta.pagination.cursor")
        """
        if not path:
            return data

        parts = path.split(".")
        current = data

        for i, part in enumerate(parts):
            if current is None:
                return default

            # Check for array indexing syntax, e.g. "users[0]" or "users[*]"
            match = re.match(r"^(\w+)\[(\*|\d+)\]$", part)
            if match:
                key, idx = match.groups()
                if isinstance(current, dict) and key in current:
                    current = current[key]
                else:
                    return default

                if not isinstance(current, list):
                    return default

                if idx == "*":
                    # Wildcard across list; collect subsequent path for each element
                    remaining_path = ".".join(parts[i + 1 :])
                    if not remaining_path:
                        return current
                    return [
                        JsonExtractor.get_value(item, remaining_path, default)
                        for item in current
                    ]
                else:
                    int_idx = int(idx)
                    if 0 <= int_idx < len(current):
                        current = current[int_idx]
                    else:
                        return default
            else:
                if isinstance(current, dict):
                    if part in current:
                        current = current[part]
                    else:
                        return default
                elif isinstance(current, list) and part.isdigit():
                    idx = int(part)
                    if 0 <= idx < len(current):
                        current = current[idx]
                    else:
                        return default
                else:
                    return default

        return current

    @staticmethod
    def extract_records(
        data: Any,
        record_path: Optional[str] = None,
        field_mapping: Optional[Dict[str, str]] = None,
    ) -> List[Dict[str, Any]]:
        """Extract a list of records from JSON with optional field projection.

        Args:
            data: Decoded JSON dictionary or list.
            record_path: Dot notation path to record array (e.g. "data.items").
            field_mapping: Dict mapping output field name -> JSON field path.
        """
        records_raw = (
            JsonExtractor.get_value(data, record_path)
            if record_path
            else data
        )

        if not isinstance(records_raw, list):
            if isinstance(records_raw, dict):
                records_raw = [records_raw]
            else:
                return []

        if not field_mapping:
            return [
                r if isinstance(r, dict) else {"value": r} for r in records_raw
            ]

        results: List[Dict[str, Any]] = []
        for r in records_raw:
            record_dict: Dict[str, Any] = {}
            for out_key, in_path in field_mapping.items():
                record_dict[out_key] = JsonExtractor.get_value(r, in_path)
            results.append(record_dict)

        return results

    @staticmethod
    def flatten_dict(
        data: Dict[str, Any],
        parent_key: str = "",
        sep: str = "_",
    ) -> Dict[str, Any]:
        """Flatten nested dictionaries and lists into a flat single-level dict."""
        items: List[Tuple[str, Any]] = []
        for k, v in data.items():
            new_key = f"{parent_key}{sep}{k}" if parent_key else str(k)
            if isinstance(v, dict):
                items.extend(
                    JsonExtractor.flatten_dict(v, new_key, sep=sep).items()
                )
            elif isinstance(v, list):
                if v and isinstance(v[0], dict):
                    # Complex list: serialize to JSON string for tabular compatibility
                    items.append((new_key, json.dumps(v, ensure_ascii=False)))
                else:
                    items.append((new_key, ", ".join(str(x) for x in v)))
            else:
                items.append((new_key, v))
        return dict(items)

    @staticmethod
    def search_keys(data: Any, target_key: str) -> List[Any]:
        """Recursively locate all values associated with a specific key in JSON."""
        results: List[Any] = []

        def _search(node: Any) -> None:
            if isinstance(node, dict):
                for k, v in node.items():
                    if k == target_key:
                        results.append(v)
                    _search(v)
            elif isinstance(node, list):
                for item in node:
                    _search(item)

        _search(data)
        return results


# ---------------------------------------------------------------------------
# Rate Limiting & Robots.txt Compliance Engine
# ---------------------------------------------------------------------------


class RateLimiter:
    """Thread-safe and coroutine-safe per-domain rate limiter with jitter."""

    def __init__(
        self, default_delay: float = 1.0, default_jitter: float = 0.5
    ) -> None:
        self.default_delay = default_delay
        self.default_jitter = default_jitter
        self._last_access: Dict[str, float] = {}
        self._async_lock = asyncio.Lock()

    @staticmethod
    def _get_domain(url: str) -> str:
        """Extract domain authority from URL."""
        parsed = urllib.parse.urlparse(url)
        return (parsed.netloc or "default").lower()

    async def wait_async(
        self,
        url: str,
        delay: Optional[float] = None,
        jitter: Optional[float] = None,
    ) -> float:
        """Pause asynchronous execution to respect domain rate limits."""
        domain = self._get_domain(url)
        min_delay = delay if delay is not None else self.default_delay
        jit = jitter if jitter is not None else self.default_jitter

        async with self._async_lock:
            now = time.monotonic()
            last = self._last_access.get(domain, 0.0)
            target_delay = min_delay + random.uniform(0.0, jit)
            elapsed = now - last

            if elapsed < target_delay:
                sleep_time = target_delay - elapsed
                await asyncio.sleep(sleep_time)
                waited = sleep_time
            else:
                waited = 0.0

            self._last_access[domain] = time.monotonic()
            return waited

    def wait_sync(
        self,
        url: str,
        delay: Optional[float] = None,
        jitter: Optional[float] = None,
    ) -> float:
        """Pause synchronous execution to respect domain rate limits."""
        domain = self._get_domain(url)
        min_delay = delay if delay is not None else self.default_delay
        jit = jitter if jitter is not None else self.default_jitter

        now = time.monotonic()
        last = self._last_access.get(domain, 0.0)
        target_delay = min_delay + random.uniform(0.0, jit)
        elapsed = now - last

        if elapsed < target_delay:
            sleep_time = target_delay - elapsed
            time.sleep(sleep_time)
            waited = sleep_time
        else:
            waited = 0.0

        self._last_access[domain] = time.monotonic()
        return waited


class RobotsChecker:
    """Caches and validates robots.txt compliance per host."""

    def __init__(self, cache_ttl_seconds: float = 3600.0) -> None:
        self.cache_ttl = cache_ttl_seconds
        self._parsers: Dict[str, Tuple[urllib.robotparser.RobotFileParser, float]] = {}

    def _get_robots_url(self, url: str) -> str:
        parsed = urllib.parse.urlparse(url)
        return f"{parsed.scheme}://{parsed.netloc}/robots.txt"

    def can_fetch(self, url: str, user_agent: str) -> bool:
        """Check whether fetching URL is allowed under robots.txt."""
        domain = urllib.parse.urlparse(url).netloc.lower()
        now = time.monotonic()

        if domain in self._parsers:
            parser, timestamp = self._parsers[domain]
            if now - timestamp < self.cache_ttl:
                return parser.can_fetch(user_agent, url)

        robots_url = self._get_robots_url(url)
        parser = urllib.robotparser.RobotFileParser()
        parser.set_url(robots_url)
        try:
            parser.read()
            self._parsers[domain] = (parser, now)
            return parser.can_fetch(user_agent, url)
        except Exception as e:
            logger.debug(
                f"Could not retrieve robots.txt for {domain}: {e}; proceeding."
            )
            # Permissive default on network error fetching robots.txt
            return True


# ---------------------------------------------------------------------------
# Data Export Engine (CSV & JSON)
# ---------------------------------------------------------------------------


class DataExporter:
    """Comprehensive export engine for CSV, JSON, JSONL, and Pandas."""

    @staticmethod
    def to_csv(
        data: Sequence[Dict[str, Any]],
        filepath: Union[str, Path],
        fieldnames: Optional[Sequence[str]] = None,
        encoding: str = "utf-8-sig",
        flatten_nested: bool = True,
    ) -> Path:
        """Export tabular records to an RFC 4180 compliant CSV file.

        Args:
            data: Sequence of dictionary records.
            filepath: Destination file path.
            fieldnames: Optional explicit column order. Discovers union if None.
            encoding: Text encoding ('utf-8-sig' ensures Excel compatibility).
            flatten_nested: Automatically flatten sub-dictionaries and lists.
        """
        p = Path(filepath)
        p.parent.mkdir(parents=True, exist_ok=True)

        if not data:
            p.write_text("", encoding=encoding)
            return p

        # Normalize and flatten records if needed
        processed_data: List[Dict[str, Any]] = []
        for row in data:
            if flatten_nested:
                processed_data.append(JsonExtractor.flatten_dict(row))
            else:
                processed_data.append(
                    {
                        k: (
                            json.dumps(v, ensure_ascii=False)
                            if isinstance(v, (dict, list))
                            else v
                        )
                        for k, v in row.items()
                    }
                )

        # Discover union of keys if not explicitly supplied
        if not fieldnames:
            ordered_keys: Dict[str, None] = {}
            for row in processed_data:
                for k in row.keys():
                    ordered_keys[k] = None
            resolved_fields = list(ordered_keys.keys())
        else:
            resolved_fields = list(fieldnames)

        with open(p, mode="w", newline="", encoding=encoding) as f:
            writer = csv.DictWriter(
                f,
                fieldnames=resolved_fields,
                extrasaction="ignore",
                quoting=csv.QUOTE_MINIMAL,
            )
            writer.writeheader()
            writer.writerows(processed_data)

        logger.info(
            f"Successfully exported {len(processed_data)} records to CSV: {p}"
        )
        return p

    @staticmethod
    def to_json(
        data: Any,
        filepath: Union[str, Path],
        indent: int = 2,
        ensure_ascii: bool = False,
    ) -> Path:
        """Export records or structured object to pretty formatted JSON."""
        p = Path(filepath)
        p.parent.mkdir(parents=True, exist_ok=True)

        def _json_serial(obj: Any) -> Any:
            if isinstance(obj, (datetime.date, datetime.datetime)):
                return obj.isoformat()
            if isinstance(obj, (set, frozenset)):
                return list(obj)
            if isinstance(obj, Path):
                return str(obj)
            return str(obj)

        with open(p, "w", encoding="utf-8") as f:
            json.dump(
                data,
                f,
                indent=indent,
                ensure_ascii=ensure_ascii,
                default=_json_serial,
            )

        logger.info(f"Successfully exported data to JSON: {p}")
        return p

    @staticmethod
    def to_jsonl(
        data: Sequence[Any],
        filepath: Union[str, Path],
        ensure_ascii: bool = False,
    ) -> Path:
        """Export records as streaming JSON Lines (one JSON object per line)."""
        p = Path(filepath)
        p.parent.mkdir(parents=True, exist_ok=True)

        def _json_serial(obj: Any) -> Any:
            if isinstance(obj, (datetime.date, datetime.datetime)):
                return obj.isoformat()
            if isinstance(obj, Path):
                return str(obj)
            return str(obj)

        with open(p, "w", encoding="utf-8") as f:
            for item in data:
                line = json.dumps(
                    item, ensure_ascii=ensure_ascii, default=_json_serial
                )
                f.write(f"{line}\n")

        logger.info(f"Successfully exported {len(data)} items to JSONL: {p}")
        return p

    @staticmethod
    def to_dataframe(data: Sequence[Dict[str, Any]]) -> Any:
        """Convert sequence of records to a pandas DataFrame if installed."""
        if not PANDAS_AVAILABLE:
            raise ImportError(
                "pandas is required for to_dataframe. Install via 'pip install pandas'."
            )
        return pd.DataFrame(data)


# ---------------------------------------------------------------------------
# High-Level Web Scraper Engine (Async & Sync)
# ---------------------------------------------------------------------------


class WebScraper:
    """High-level scraping engine orchestrating HTTP fetching, parsing,
    rate limiting, pagination, and multi-format export.
    """

    def __init__(self, config: Optional[ScraperConfig] = None) -> None:
        self.config = config or ScraperConfig()
        self.rate_limiter = RateLimiter(
            default_delay=self.config.rate_limit_per_domain,
            default_jitter=self.config.rate_limit_jitter,
        )
        self.robots_checker = (
            RobotsChecker() if self.config.respect_robots_txt else None
        )
        self._async_client: Optional[httpx.AsyncClient] = None
        self._sync_client: Optional[httpx.Client] = None

    # -----------------------------------------------------------------------
    # Lifecycle & Client Management
    # -----------------------------------------------------------------------

    def _ensure_sync_client(self) -> httpx.Client:
        if not HTTPX_AVAILABLE:
            raise ImportError(
                "httpx is required. Install via 'pip install httpx'."
            )
        if self._sync_client is None or self._sync_client.is_closed:
            self._sync_client = httpx.Client(
                follow_redirects=self.config.follow_redirects,
                verify=self.config.verify_ssl,
                timeout=self.config.timeout,
                proxy=self.config.proxy,
                cookies=self.config.cookies,
            )
        return self._sync_client

    async def _ensure_async_client(self) -> httpx.AsyncClient:
        if not HTTPX_AVAILABLE:
            raise ImportError(
                "httpx is required. Install via 'pip install httpx'."
            )
        if self._async_client is None or self._async_client.is_closed:
            self._async_client = httpx.AsyncClient(
                follow_redirects=self.config.follow_redirects,
                verify=self.config.verify_ssl,
                timeout=self.config.timeout,
                proxy=self.config.proxy,
                cookies=self.config.cookies,
            )
        return self._async_client

    async def close_async(self) -> None:
        """Close asynchronous HTTP client session."""
        if self._async_client and not self._async_client.is_closed:
            await self._async_client.aclose()
            self._async_client = None

    def close(self) -> None:
        """Close synchronous HTTP client session."""
        if self._sync_client and not self._sync_client.is_closed:
            self._sync_client.close()
            self._sync_client = None

    async def __aenter__(self) -> WebScraper:
        await self._ensure_async_client()
        return self

    async def __aexit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        await self.close_async()

    def __enter__(self) -> WebScraper:
        self._ensure_sync_client()
        return self

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        self.close()

    # -----------------------------------------------------------------------
    # Asynchronous Fetching
    # -----------------------------------------------------------------------

    async def fetch_async(
        self,
        url: str,
        method: str = "GET",
        params: Optional[Dict[str, Any]] = None,
        data: Optional[Any] = None,
        json_data: Optional[Any] = None,
        headers: Optional[Dict[str, str]] = None,
    ) -> ScraperResponse:
        """Fetch URL asynchronously with rate limiting, retries, and robots checking."""
        client = await self._ensure_async_client()
        merged_headers = self.config.get_merged_headers(headers)

        if self.robots_checker and not self.robots_checker.can_fetch(
            url, merged_headers.get("User-Agent", "*")
        ):
            raise PermissionError(
                f"Fetching {url} is prohibited by site robots.txt policy."
            )

        # Apply rate limiting
        await self.rate_limiter.wait_async(url)

        attempt = 0
        backoff = self.config.retry_backoff_factor

        while attempt < self.config.max_retries:
            attempt += 1
            t0 = time.perf_counter()
            try:
                resp = await client.request(
                    method=method,
                    url=url,
                    params=params,
                    data=data,
                    json=json_data,
                    headers=merged_headers,
                )
                elapsed = time.perf_counter() - t0

                if resp.status_code in (429, 500, 502, 503, 504):
                    if attempt < self.config.max_retries:
                        sleep_time = (backoff**attempt) + random.uniform(
                            0.2, 0.8
                        )
                        logger.warning(
                            f"HTTP {resp.status_code} for {url}. Retrying in {sleep_time:.2f}s (attempt {attempt})."
                        )
                        await asyncio.sleep(sleep_time)
                        continue

                # Check if content type is JSON
                content_type = resp.headers.get("content-type", "").lower()
                is_json = "application/json" in content_type
                parsed_json = None
                if is_json:
                    try:
                        parsed_json = resp.json()
                    except Exception:
                        pass

                return ScraperResponse(
                    url=str(resp.url),
                    status_code=resp.status_code,
                    headers=dict(resp.headers),
                    text=resp.text,
                    content=resp.content,
                    elapsed_seconds=elapsed,
                    is_json=is_json,
                    json_data=parsed_json,
                )

            except (httpx.RequestError, asyncio.TimeoutError) as exc:
                elapsed = time.perf_counter() - t0
                if attempt < self.config.max_retries:
                    sleep_time = (backoff**attempt) + random.uniform(0.2, 0.8)
                    logger.warning(
                        f"Request failed ({type(exc).__name__}): {exc}. Retrying in {sleep_time:.2f}s."
                    )
                    await asyncio.sleep(sleep_time)
                else:
                    raise exc

        raise RuntimeError(
            f"Failed to fetch {url} after {self.config.max_retries} attempts."
        )

    async def scrape_page_async(
        self,
        url: str,
        headers: Optional[Dict[str, str]] = None,
    ) -> ParsedDocument:
        """Fetch and return parsed HTML document asynchronously."""
        resp = await self.fetch_async(url, headers=headers)
        return resp.document(parser=self.config.preferred_parser)

    async def scrape_json_async(
        self,
        url: str,
        params: Optional[Dict[str, Any]] = None,
        headers: Optional[Dict[str, str]] = None,
    ) -> Any:
        """Fetch REST endpoint and return parsed JSON payload asynchronously."""
        resp = await self.fetch_async(url, params=params, headers=headers)
        return resp.json()

    async def scrape_items_async(
        self,
        url: str,
        item_selector: str,
        field_extractors: Dict[str, Union[str, Callable[[Tag], Any]]],
        headers: Optional[Dict[str, str]] = None,
    ) -> List[Dict[str, Any]]:
        """Scrape repeated structured items from an HTML page asynchronously."""
        doc = await self.scrape_page_async(url, headers=headers)
        items: List[Dict[str, Any]] = []

        for element in doc.select(item_selector):
            row: Dict[str, Any] = {}
            for field_name, extractor in field_extractors.items():
                if callable(extractor):
                    row[field_name] = extractor(element)
                elif isinstance(extractor, str):
                    if extractor.startswith("@"):
                        attr_name = extractor[1:]
                        row[field_name] = (
                            element.get(attr_name, "")
                            if element.has_attr(attr_name)
                            else ""
                        )
                    else:
                        sub = element.select_one(extractor)
                        row[field_name] = (
                            sub.get_text(separator=" ").strip() if sub else ""
                        )
            items.append(row)

        return items

    async def paginate_async(
        self,
        start_url: str,
        pagination_config: PaginationConfig,
        item_extractor: Optional[
            Callable[[ScraperResponse], List[Dict[str, Any]]]
        ] = None,
    ) -> AsyncGenerator[Tuple[ScraperResponse, List[Dict[str, Any]]], None]:
        """Asynchronously navigate through paginated pages yielding responses and items."""
        current_url = start_url
        page_num = pagination_config.start_page
        pages_scraped = 0
        total_items_yielded = 0
        visited_urls: Set[str] = set()
        cursor_val: Optional[str] = None

        while pages_scraped < pagination_config.max_pages:
            if current_url in visited_urls:
                logger.info(
                    f"URL already visited: {current_url}. Terminating pagination."
                )
                break
            visited_urls.add(current_url)

            # Build query params if CURSOR strategy
            fetch_params: Dict[str, Any] = {}
            if (
                pagination_config.strategy == PaginationStrategy.JSON_CURSOR
                and cursor_val
            ):
                fetch_params[pagination_config.cursor_param] = cursor_val

            logger.info(
                f"[Pagination Page {page_num}] Fetching {current_url}..."
            )
            response = await self.fetch_async(
                current_url, params=fetch_params if fetch_params else None
            )
            pages_scraped += 1

            if not response.ok:
                logger.warning(
                    f"Pagination stopped on HTTP {response.status_code} at {current_url}"
                )
                break

            if (
                pagination_config.stop_condition
                and pagination_config.stop_condition(response)
            ):
                logger.info(
                    "Stop condition matched. Halting pagination loop."
                )
                break

            items: List[Dict[str, Any]] = []
            if item_extractor:
                items = item_extractor(response)
                total_items_yielded += len(items)

            yield response, items

            if (
                pagination_config.max_items
                and total_items_yielded >= pagination_config.max_items
            ):
                logger.info(
                    f"Reached max items limit ({pagination_config.max_items}). Stopping."
                )
                break

            # Polite delay between page requests
            await asyncio.sleep(
                pagination_config.delay_between_pages
                + random.uniform(0.0, pagination_config.delay_jitter)
            )

            # Resolve next URL / cursor based on strategy
            strat = pagination_config.strategy
            if strat == PaginationStrategy.NEXT_BUTTON:
                if not pagination_config.next_selector:
                    raise ValueError(
                        "next_selector is required for NEXT_BUTTON strategy."
                    )
                doc = response.document(parser=self.config.preferred_parser)
                next_elem = doc.select_one(pagination_config.next_selector)
                if not next_elem or not next_elem.get("href"):
                    logger.info("No next link found. Pagination complete.")
                    break
                next_href = next_elem["href"]
                current_url = urllib.parse.urljoin(current_url, next_href)
                page_num += 1

            elif strat == PaginationStrategy.URL_PATTERN:
                if not pagination_config.url_pattern:
                    raise ValueError(
                        "url_pattern is required for URL_PATTERN strategy."
                    )
                page_num += pagination_config.step
                offset = (page_num - 1) * pagination_config.offset_step
                current_url = pagination_config.url_pattern.format(
                    page=page_num,
                    page_zero=page_num - 1,
                    offset=offset,
                )

            elif strat == PaginationStrategy.QUERY_PARAM:
                page_num += pagination_config.step
                parsed = urllib.parse.urlparse(current_url)
                qs = urllib.parse.parse_qs(parsed.query)
                qs[pagination_config.page_param] = [str(page_num)]
                if pagination_config.offset_param:
                    offset = (page_num - 1) * pagination_config.offset_step
                    qs[pagination_config.offset_param] = [str(offset)]
                new_query = urllib.parse.urlencode(qs, doseq=True)
                current_url = urllib.parse.urlunparse(
                    parsed._replace(query=new_query)
                )

            elif strat == PaginationStrategy.JSON_CURSOR:
                if not pagination_config.cursor_path:
                    raise ValueError(
                        "cursor_path is required for JSON_CURSOR strategy."
                    )
                json_data = response.json()
                cursor_val = JsonExtractor.get_value(
                    json_data, pagination_config.cursor_path
                )
                if not cursor_val:
                    logger.info("Cursor token exhausted. Pagination complete.")
                    break
                page_num += 1

            elif strat == PaginationStrategy.JSON_PAGE:
                page_num += pagination_config.step
                parsed = urllib.parse.urlparse(current_url)
                qs = urllib.parse.parse_qs(parsed.query)
                qs[pagination_config.page_param] = [str(page_num)]
                new_query = urllib.parse.urlencode(qs, doseq=True)
                current_url = urllib.parse.urlunparse(
                    parsed._replace(query=new_query)
                )
            else:
                break

    async def scrape_all_items_async(
        self,
        start_url: str,
        pagination_config: PaginationConfig,
        item_extractor: Callable[[ScraperResponse], List[Dict[str, Any]]],
    ) -> List[Dict[str, Any]]:
        """Paginate through all available pages and aggregate all scraped items."""
        all_items: List[Dict[str, Any]] = []
        async for _, page_items in self.paginate_async(
            start_url, pagination_config, item_extractor
        ):
            all_items.extend(page_items)
            if (
                pagination_config.max_items
                and len(all_items) >= pagination_config.max_items
            ):
                all_items = all_items[: pagination_config.max_items]
                break
        return all_items

    # -----------------------------------------------------------------------
    # Synchronous Fetching & Pagination
    # -----------------------------------------------------------------------

    def fetch(
        self,
        url: str,
        method: str = "GET",
        params: Optional[Dict[str, Any]] = None,
        data: Optional[Any] = None,
        json_data: Optional[Any] = None,
        headers: Optional[Dict[str, str]] = None,
    ) -> ScraperResponse:
        """Fetch URL synchronously with rate limiting, retries, and robots checking."""
        client = self._ensure_sync_client()
        merged_headers = self.config.get_merged_headers(headers)

        if self.robots_checker and not self.robots_checker.can_fetch(
            url, merged_headers.get("User-Agent", "*")
        ):
            raise PermissionError(
                f"Fetching {url} is prohibited by site robots.txt policy."
            )

        # Apply rate limiting
        self.rate_limiter.wait_sync(url)

        attempt = 0
        backoff = self.config.retry_backoff_factor

        while attempt < self.config.max_retries:
            attempt += 1
            t0 = time.perf_counter()
            try:
                resp = client.request(
                    method=method,
                    url=url,
                    params=params,
                    data=data,
                    json=json_data,
                    headers=merged_headers,
                )
                elapsed = time.perf_counter() - t0

                if resp.status_code in (429, 500, 502, 503, 504):
                    if attempt < self.config.max_retries:
                        sleep_time = (backoff**attempt) + random.uniform(
                            0.2, 0.8
                        )
                        logger.warning(
                            f"HTTP {resp.status_code} for {url}. Retrying in {sleep_time:.2f}s."
                        )
                        time.sleep(sleep_time)
                        continue

                content_type = resp.headers.get("content-type", "").lower()
                is_json = "application/json" in content_type
                parsed_json = None
                if is_json:
                    try:
                        parsed_json = resp.json()
                    except Exception:
                        pass

                return ScraperResponse(
                    url=str(resp.url),
                    status_code=resp.status_code,
                    headers=dict(resp.headers),
                    text=resp.text,
                    content=resp.content,
                    elapsed_seconds=elapsed,
                    is_json=is_json,
                    json_data=parsed_json,
                )

            except (httpx.RequestError, TimeoutError) as exc:
                elapsed = time.perf_counter() - t0
                if attempt < self.config.max_retries:
                    sleep_time = (backoff**attempt) + random.uniform(0.2, 0.8)
                    logger.warning(
                        f"Request failed ({type(exc).__name__}): {exc}. Retrying in {sleep_time:.2f}s."
                    )
                    time.sleep(sleep_time)
                else:
                    raise exc

        raise RuntimeError(
            f"Failed to fetch {url} after {self.config.max_retries} attempts."
        )

    def scrape_page(
        self,
        url: str,
        headers: Optional[Dict[str, str]] = None,
    ) -> ParsedDocument:
        """Fetch and return parsed HTML document synchronously."""
        resp = self.fetch(url, headers=headers)
        return resp.document(parser=self.config.preferred_parser)

    def scrape_json(
        self,
        url: str,
        params: Optional[Dict[str, Any]] = None,
        headers: Optional[Dict[str, str]] = None,
    ) -> Any:
        """Fetch REST endpoint and return parsed JSON payload synchronously."""
        resp = self.fetch(url, params=params, headers=headers)
        return resp.json()

    def scrape_items(
        self,
        url: str,
        item_selector: str,
        field_extractors: Dict[str, Union[str, Callable[[Tag], Any]]],
        headers: Optional[Dict[str, str]] = None,
    ) -> List[Dict[str, Any]]:
        """Scrape repeated structured items from an HTML page synchronously."""
        doc = self.scrape_page(url, headers=headers)
        items: List[Dict[str, Any]] = []

        for element in doc.select(item_selector):
            row: Dict[str, Any] = {}
            for field_name, extractor in field_extractors.items():
                if callable(extractor):
                    row[field_name] = extractor(element)
                elif isinstance(extractor, str):
                    if extractor.startswith("@"):
                        attr_name = extractor[1:]
                        row[field_name] = (
                            element.get(attr_name, "")
                            if element.has_attr(attr_name)
                            else ""
                        )
                    else:
                        sub = element.select_one(extractor)
                        row[field_name] = (
                            sub.get_text(separator=" ").strip() if sub else ""
                        )
            items.append(row)

        return items

    def paginate(
        self,
        start_url: str,
        pagination_config: PaginationConfig,
        item_extractor: Optional[
            Callable[[ScraperResponse], List[Dict[str, Any]]]
        ] = None,
    ) -> Generator[Tuple[ScraperResponse, List[Dict[str, Any]]], None, None]:
        """Synchronously navigate through paginated pages yielding responses and items."""
        current_url = start_url
        page_num = pagination_config.start_page
        pages_scraped = 0
        total_items_yielded = 0
        visited_urls: Set[str] = set()
        cursor_val: Optional[str] = None

        while pages_scraped < pagination_config.max_pages:
            if current_url in visited_urls:
                logger.info(
                    f"URL already visited: {current_url}. Stopping pagination."
                )
                break
            visited_urls.add(current_url)

            fetch_params: Dict[str, Any] = {}
            if (
                pagination_config.strategy == PaginationStrategy.JSON_CURSOR
                and cursor_val
            ):
                fetch_params[pagination_config.cursor_param] = cursor_val

            logger.info(
                f"[Pagination Page {page_num}] Fetching {current_url}..."
            )
            response = self.fetch(
                current_url, params=fetch_params if fetch_params else None
            )
            pages_scraped += 1

            if not response.ok:
                logger.warning(
                    f"Pagination stopped on HTTP {response.status_code} at {current_url}"
                )
                break

            if (
                pagination_config.stop_condition
                and pagination_config.stop_condition(response)
            ):
                logger.info(
                    "Stop condition matched. Halting pagination loop."
                )
                break

            items: List[Dict[str, Any]] = []
            if item_extractor:
                items = item_extractor(response)
                total_items_yielded += len(items)

            yield response, items

            if (
                pagination_config.max_items
                and total_items_yielded >= pagination_config.max_items
            ):
                logger.info(
                    f"Reached max items limit ({pagination_config.max_items}). Stopping."
                )
                break

            time.sleep(
                pagination_config.delay_between_pages
                + random.uniform(0.0, pagination_config.delay_jitter)
            )

            strat = pagination_config.strategy
            if strat == PaginationStrategy.NEXT_BUTTON:
                if not pagination_config.next_selector:
                    raise ValueError(
                        "next_selector is required for NEXT_BUTTON strategy."
                    )
                doc = response.document(parser=self.config.preferred_parser)
                next_elem = doc.select_one(pagination_config.next_selector)
                if not next_elem or not next_elem.get("href"):
                    logger.info("No next link found. Pagination complete.")
                    break
                next_href = next_elem["href"]
                current_url = urllib.parse.urljoin(current_url, next_href)
                page_num += 1

            elif strat == PaginationStrategy.URL_PATTERN:
                if not pagination_config.url_pattern:
                    raise ValueError(
                        "url_pattern is required for URL_PATTERN strategy."
                    )
                page_num += pagination_config.step
                offset = (page_num - 1) * pagination_config.offset_step
                current_url = pagination_config.url_pattern.format(
                    page=page_num,
                    page_zero=page_num - 1,
                    offset=offset,
                )

            elif strat == PaginationStrategy.QUERY_PARAM:
                page_num += pagination_config.step
                parsed = urllib.parse.urlparse(current_url)
                qs = urllib.parse.parse_qs(parsed.query)
                qs[pagination_config.page_param] = [str(page_num)]
                if pagination_config.offset_param:
                    offset = (page_num - 1) * pagination_config.offset_step
                    qs[pagination_config.offset_param] = [str(offset)]
                new_query = urllib.parse.urlencode(qs, doseq=True)
                current_url = urllib.parse.urlunparse(
                    parsed._replace(query=new_query)
                )

            elif strat == PaginationStrategy.JSON_CURSOR:
                if not pagination_config.cursor_path:
                    raise ValueError(
                        "cursor_path is required for JSON_CURSOR strategy."
                    )
                json_data = response.json()
                cursor_val = JsonExtractor.get_value(
                    json_data, pagination_config.cursor_path
                )
                if not cursor_val:
                    logger.info("Cursor token exhausted. Pagination complete.")
                    break
                page_num += 1

            elif strat == PaginationStrategy.JSON_PAGE:
                page_num += pagination_config.step
                parsed = urllib.parse.urlparse(current_url)
                qs = urllib.parse.parse_qs(parsed.query)
                qs[pagination_config.page_param] = [str(page_num)]
                new_query = urllib.parse.urlencode(qs, doseq=True)
                current_url = urllib.parse.urlunparse(
                    parsed._replace(query=new_query)
                )
            else:
                break

    def scrape_all_items(
        self,
        start_url: str,
        pagination_config: PaginationConfig,
        item_extractor: Callable[[ScraperResponse], List[Dict[str, Any]]],
    ) -> List[Dict[str, Any]]:
        """Paginate through all available pages synchronously and aggregate items."""
        all_items: List[Dict[str, Any]] = []
        for _, page_items in self.paginate(
            start_url, pagination_config, item_extractor
        ):
            all_items.extend(page_items)
            if (
                pagination_config.max_items
                and len(all_items) >= pagination_config.max_items
            ):
                all_items = all_items[: pagination_config.max_items]
                break
        return all_items

    # -----------------------------------------------------------------------
    # Direct Export Helpers
    # -----------------------------------------------------------------------

    def export_to_csv(
        self,
        data: Sequence[Dict[str, Any]],
        filepath: Union[str, Path],
        fieldnames: Optional[Sequence[str]] = None,
        encoding: str = "utf-8-sig",
        flatten_nested: bool = True,
    ) -> Path:
        """Export dataset to CSV file."""
        return DataExporter.to_csv(
            data,
            filepath,
            fieldnames=fieldnames,
            encoding=encoding,
            flatten_nested=flatten_nested,
        )

    def export_to_json(
        self,
        data: Any,
        filepath: Union[str, Path],
        indent: int = 2,
        ensure_ascii: bool = False,
    ) -> Path:
        """Export dataset to JSON file."""
        return DataExporter.to_json(
            data, filepath, indent=indent, ensure_ascii=ensure_ascii
        )

    def export_to_jsonl(
        self,
        data: Sequence[Any],
        filepath: Union[str, Path],
        ensure_ascii: bool = False,
    ) -> Path:
        """Export dataset to JSONL file."""
        return DataExporter.to_jsonl(
            data, filepath, ensure_ascii=ensure_ascii
        )
