"""Browser automation package for AI Platform."""

from ai_platform.automation.browser.driver import (
    ActionResult,
    BaseDriverBackend,
    BrowserBackend,
    BrowserConfig,
    BrowserDriver,
    BrowserEngine,
    CookieItem,
    PlaywrightBackend,
    ProxyConfig,
    SeleniumBackend,
    SyncBrowserDriver,
    UnifiedBrowserDriver,
    ViewportConfig,
    WaitState,
)

__all__ = [
    "ActionResult",
    "BaseDriverBackend",
    "BrowserBackend",
    "BrowserConfig",
    "BrowserDriver",
    "BrowserEngine",
    "CookieItem",
    "PlaywrightBackend",
    "ProxyConfig",
    "SeleniumBackend",
    "SyncBrowserDriver",
    "UnifiedBrowserDriver",
    "ViewportConfig",
    "WaitState",
]
