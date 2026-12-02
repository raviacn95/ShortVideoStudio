"""Automation package for AI Platform."""

from ai_platform.automation.browser.driver import (
    BrowserConfig,
    BrowserDriver,
    SyncBrowserDriver,
    UnifiedBrowserDriver,
)
from ai_platform.automation.scraping.scraper import (
    DataExporter,
    JsonExtractor,
    PaginationConfig,
    ParsedDocument,
    WebScraper,
)

__all__ = [
    "BrowserConfig",
    "BrowserDriver",
    "DataExporter",
    "JsonExtractor",
    "PaginationConfig",
    "ParsedDocument",
    "SyncBrowserDriver",
    "UnifiedBrowserDriver",
    "WebScraper",
]
