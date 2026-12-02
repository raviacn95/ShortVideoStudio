"""Unified Browser Driver for AI Platform.

Provides a robust, unified browser automation interface supporting:
- Playwright as the primary asynchronous engine (Chromium, Firefox, WebKit)
- Selenium WebDriver as seamless fallback (Chrome, Firefox, Edge)
- Core actions: navigation, search, form filling, login flows, screenshots, file downloads
- Comprehensive cookie lifecycle management (save/load/export/import JSON)
- Advanced anti-detection and stealth evasions (navigator spoofing, permissions, WebGL, plugins)
- Proxy integration (HTTP/HTTPS/SOCKS5 with authentication)
- Flexible wait strategies (selector visibility/attachment, network idle, URL pattern, custom JS function)
- Synchronous and asynchronous runtime contexts
"""

from __future__ import annotations

import asyncio
import base64
import json
import logging
import os
import random
import re
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import (
    Any,
    Callable,
    Dict,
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
# Optional Third-Party Imports & Availability Flags
# ---------------------------------------------------------------------------
try:
    import playwright
    from playwright.async_api import (
        Browser as PlaywrightBrowser,
        BrowserContext as PlaywrightContext,
        Download as PlaywrightDownload,
        ElementHandle as PlaywrightElementHandle,
        Page as PlaywrightPage,
        Playwright as AsyncPlaywright,
        TimeoutError as PlaywrightTimeoutError,
        async_playwright,
    )

    PLAYWRIGHT_AVAILABLE = True
except ImportError:
    PLAYWRIGHT_AVAILABLE = False
    AsyncPlaywright = None  # type: ignore
    PlaywrightBrowser = None  # type: ignore
    PlaywrightContext = None  # type: ignore
    PlaywrightPage = None  # type: ignore
    PlaywrightDownload = None  # type: ignore
    PlaywrightElementHandle = None  # type: ignore
    PlaywrightTimeoutError = TimeoutError  # type: ignore

try:
    import selenium
    from selenium import webdriver
    from selenium.common.exceptions import (
        NoSuchElementException,
        StaleElementReferenceException,
        TimeoutException as SeleniumTimeoutException,
        WebDriverException,
    )
    from selenium.webdriver.chrome.options import Options as ChromeOptions
    from selenium.webdriver.common.by import By
    from selenium.webdriver.common.keys import Keys
    from selenium.webdriver.edge.options import Options as EdgeOptions
    from selenium.webdriver.firefox.options import Options as FirefoxOptions
    from selenium.webdriver.remote.webelement import WebElement
    from selenium.webdriver.support import expected_conditions as EC
    from selenium.webdriver.support.ui import Select, WebDriverWait

    SELENIUM_AVAILABLE = True
except ImportError:
    SELENIUM_AVAILABLE = False
    webdriver = None  # type: ignore
    ChromeOptions = None  # type: ignore
    FirefoxOptions = None  # type: ignore
    EdgeOptions = None  # type: ignore
    By = None  # type: ignore
    Keys = None  # type: ignore
    WebDriverWait = None  # type: ignore
    EC = None  # type: ignore
    Select = None  # type: ignore
    SeleniumTimeoutException = TimeoutError  # type: ignore

T = TypeVar("T")

# ---------------------------------------------------------------------------
# Enums and Data Models
# ---------------------------------------------------------------------------


class BrowserBackend(str, Enum):
    """Underlying browser automation framework."""

    AUTO = "auto"
    PLAYWRIGHT = "playwright"
    SELENIUM = "selenium"


class BrowserEngine(str, Enum):
    """Browser engine / family."""

    CHROMIUM = "chromium"
    CHROME = "chrome"
    FIREFOX = "firefox"
    WEBKIT = "webkit"
    EDGE = "edge"


class WaitState(str, Enum):
    """Wait condition targets."""

    LOAD = "load"
    DOMCONTENTLOADED = "domcontentloaded"
    NETWORKIDLE = "networkidle"
    COMMIT = "commit"
    VISIBLE = "visible"
    ATTACHED = "attached"
    HIDDEN = "hidden"
    DETACHED = "detached"


@dataclass
class ProxyConfig:
    """Proxy server configuration."""

    server: str
    username: Optional[str] = None
    password: Optional[str] = None
    bypass: Optional[str] = None

    def to_playwright_dict(self) -> Dict[str, str]:
        """Convert to Playwright launch proxy dictionary."""
        cfg: Dict[str, str] = {"server": self.server}
        if self.username:
            cfg["username"] = self.username
        if self.password:
            cfg["password"] = self.password
        if self.bypass:
            cfg["bypass"] = self.bypass
        return cfg

    def to_selenium_arg(self) -> str:
        """Convert to Selenium command-line proxy flag."""
        return f"--proxy-server={self.server}"


@dataclass
class ViewportConfig:
    """Browser window viewport dimensions."""

    width: int = 1920
    height: int = 1080
    device_scale_factor: float = 1.0
    is_mobile: bool = False
    has_touch: bool = False


@dataclass
class CookieItem:
    """Unified cookie representation."""

    name: str
    value: str
    domain: Optional[str] = None
    path: str = "/"
    expires: Optional[float] = None
    http_only: bool = False
    secure: bool = False
    same_site: str = "Lax"  # "Strict", "Lax", "None"

    def to_dict(self) -> Dict[str, Any]:
        """Convert cookie to dictionary representation."""
        data: Dict[str, Any] = {
            "name": self.name,
            "value": self.value,
            "path": self.path,
            "httpOnly": self.http_only,
            "secure": self.secure,
            "sameSite": self.same_site,
        }
        if self.domain:
            data["domain"] = self.domain
        if self.expires is not None:
            data["expires"] = self.expires
        return data

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> CookieItem:
        """Create CookieItem from a dictionary."""
        return cls(
            name=str(data.get("name", "")),
            value=str(data.get("value", "")),
            domain=data.get("domain"),
            path=str(data.get("path", "/")),
            expires=data.get("expires") or data.get("expiry"),
            http_only=bool(data.get("httpOnly", data.get("http_only", False))),
            secure=bool(data.get("secure", False)),
            same_site=str(data.get("sameSite", data.get("same_site", "Lax"))),
        )


@dataclass
class ActionResult:
    """Standard result structure for browser operations."""

    success: bool
    data: Optional[Any] = None
    error: Optional[str] = None
    elapsed_ms: float = 0.0
    url: Optional[str] = None

    def __bool__(self) -> bool:
        return self.success


# ---------------------------------------------------------------------------
# Anti-Detection & Stealth Scripts
# ---------------------------------------------------------------------------

DEFAULT_USER_AGENTS: List[str] = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:129.0) Gecko/20100101 Firefox/129.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.5 Safari/605.1.15",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36 Edg/128.0.0.0",
]

STEALTH_EVASION_JS = """
(() => {
    // 1. Remove navigator.webdriver flag
    try {
        const newProto = Object.getPrototypeOf(navigator);
        delete newProto.webdriver;
        Object.defineProperty(navigator, 'webdriver', {
            get: () => undefined,
            configurable: true
        });
    } catch (e) {}

    // 2. Emulate window.chrome properties
    try {
        if (!window.chrome) {
            window.chrome = {};
        }
        if (!window.chrome.app) {
            window.chrome.app = {
                isInstalled: false,
                InstallState: { DISABLED: 'disabled', INSTALLED: 'installed', NOT_INSTALLED: 'not_installed' },
                RunningState: { CANNOT_RUN: 'cannot_run', READY_TO_RUN: 'ready_to_run', RUNNING: 'running' }
            };
        }
        if (!window.chrome.runtime) {
            window.chrome.runtime = {
                OnInstalledReason: { CHROME_UPDATE: 'chrome_update', INSTALL: 'install', SHARED_MODULE_UPDATE: 'shared_module_update', UPDATE: 'update' },
                OnRestartRequiredReason: { APP_UPDATE: 'app_update', OS_UPDATE: 'os_update', PERIODIC: 'periodic' },
                PlatformArch: { ARM: 'arm', ARM64: 'arm64', MIPS: 'mips', MIPS64: 'mips64', X86_32: 'x86-32', X86_64: 'x86-64' },
                PlatformNaclArch: { ARM: 'arm', MIPS: 'mips', MIPS64: 'mips64', X86_32: 'x86-32', X86_64: 'x86-64' },
                PlatformOs: { ANDROID: 'android', CROS: 'cros', LINUX: 'linux', MAC: 'mac', OPENBSD: 'openbsd', WIN: 'win' },
                RequestUpdateCheckStatus: { NO_UPDATE: 'no_update', THROTTLED: 'throttled', UPDATE_AVAILABLE: 'update_available' }
            };
        }
        if (!window.chrome.loadTimes) {
            window.chrome.loadTimes = function() {
                return {
                    commitLoadTime: Date.now() / 1000 - 0.5,
                    connectionInfo: 'http/1.1',
                    finishDocumentLoadTime: Date.now() / 1000 - 0.1,
                    finishLoadTime: Date.now() / 1000,
                    firstPaintAfterLoadTime: 0,
                    firstPaintTime: Date.now() / 1000 - 0.3,
                    navigationType: 'Other',
                    npnNegotiatedProtocol: 'unknown',
                    requestTime: Date.now() / 1000 - 0.8,
                    startLoadTime: Date.now() / 1000 - 0.7,
                    wasAlternateProtocolAvailable: false,
                    wasFetchedViaSpdy: false,
                    wasNpnNegotiated: false
                };
            };
        }
        if (!window.chrome.csi) {
            window.chrome.csi = function() {
                return {
                    startE: Date.now() - 500,
                    onloadT: Date.now(),
                    pageT: 500,
                    tran: 15
                };
            };
        }
    } catch (e) {}

    // 3. Spoof navigator plugins and mimeTypes
    try {
        const fakePlugins = [
            { name: 'Chrome PDF Plugin', filename: 'internal-pdf-viewer', description: 'Portable Document Format' },
            { name: 'Chrome PDF Viewer', filename: 'mhjfbmdgcfjbbpaeojofohoefgiehjai', description: 'Portable Document Format' },
            { name: 'Native Client', filename: 'internal-nacl-plugin', description: '' }
        ];
        Object.defineProperty(navigator, 'plugins', {
            get: () => fakePlugins,
            configurable: true
        });
    } catch (e) {}

    // 4. Spoof navigator languages
    try {
        Object.defineProperty(navigator, 'languages', {
            get: () => ['en-US', 'en'],
            configurable: true
        });
    } catch (e) {}

    // 5. Spoof permissions query for notifications
    try {
        if (window.navigator && window.navigator.permissions) {
            const originalQuery = window.navigator.permissions.query;
            window.navigator.permissions.query = (parameters) => {
                if (parameters && parameters.name === 'notifications') {
                    return Promise.resolve({ state: Notification.permission });
                }
                return originalQuery ? originalQuery.call(window.navigator.permissions, parameters) : Promise.resolve({ state: 'prompt' });
            };
        }
    } catch (e) {}

    // 6. WebGL Vendor and Renderer Spoofing
    try {
        const getParameter = WebGLRenderingContext.prototype.getParameter;
        WebGLRenderingContext.prototype.getParameter = function(parameter) {
            // UNMASKED_VENDOR_WEBGL
            if (parameter === 37445) return 'Google Inc. (Intel)';
            // UNMASKED_RENDERER_WEBGL
            if (parameter === 37446) return 'ANGLE (Intel, Intel(R) UHD Graphics Direct3D11 vs_5_0 ps_5_0, D3D11)';
            return getParameter.apply(this, arguments);
        };
        if (typeof WebGL2RenderingContext !== 'undefined') {
            const getParameter2 = WebGL2RenderingContext.prototype.getParameter;
            WebGL2RenderingContext.prototype.getParameter = function(parameter) {
                if (parameter === 37445) return 'Google Inc. (Intel)';
                if (parameter === 37446) return 'ANGLE (Intel, Intel(R) UHD Graphics Direct3D11 vs_5_0 ps_5_0, D3D11)';
                return getParameter2.apply(this, arguments);
            };
        }
    } catch (e) {}

    // 7. Fix broken dimensions in headless mode
    try {
        if (window.outerWidth === 0 && window.outerHeight === 0) {
            window.outerWidth = window.innerWidth;
            window.outerHeight = window.innerHeight;
        }
    } catch (e) {}
})();
"""


@dataclass
class BrowserConfig:
    """Comprehensive configuration options for browser driver instances."""

    backend: BrowserBackend = BrowserBackend.AUTO
    engine: BrowserEngine = BrowserEngine.CHROMIUM
    headless: bool = True
    proxy: Optional[ProxyConfig] = None
    viewport: ViewportConfig = field(default_factory=ViewportConfig)
    user_agent: Optional[str] = None
    user_data_dir: Optional[Union[str, Path]] = None
    download_dir: Optional[Union[str, Path]] = None
    timeout_ms: int = 30000
    navigation_timeout_ms: int = 45000
    anti_detection: bool = True
    stealth_scripts: List[str] = field(default_factory=list)
    locale: str = "en-US"
    timezone_id: str = "America/New_York"
    geolocation: Optional[Dict[str, float]] = None
    permissions: List[str] = field(default_factory=lambda: ["geolocation"])
    ignore_https_errors: bool = True
    extra_args: List[str] = field(default_factory=list)
    humanize_actions: bool = True
    slow_mo_ms: float = 0.0

    def get_effective_user_agent(self) -> str:
        """Resolve a realistic user-agent string."""
        if self.user_agent:
            return self.user_agent
        return random.choice(DEFAULT_USER_AGENTS)

    def get_effective_download_dir(self) -> Path:
        """Ensure and return the download directory."""
        if self.download_dir:
            p = Path(self.download_dir)
        else:
            p = Path.home() / "Downloads" / "ai_platform_browser"
        p.mkdir(parents=True, exist_ok=True)
        return p


# ---------------------------------------------------------------------------
# Base Driver Backend (Abstract Interface)
# ---------------------------------------------------------------------------


class BaseDriverBackend(ABC):
    """Abstract interface for all browser backend implementations."""

    def __init__(self, config: BrowserConfig) -> None:
        self.config = config
        self._is_running = False

    @abstractmethod
    async def start(self) -> None:
        """Initialize and launch browser process/context."""
        ...

    @abstractmethod
    async def stop(self) -> None:
        """Close browser resources and terminate process."""
        ...

    @abstractmethod
    async def navigate(
        self,
        url: str,
        wait_until: str = "load",
        timeout_ms: Optional[int] = None,
    ) -> ActionResult:
        """Navigate to a target URL."""
        ...

    @abstractmethod
    async def search(
        self,
        query: str,
        search_engine_url: str = "https://duckduckgo.com",
        input_selector: Optional[str] = None,
        submit_selector: Optional[str] = None,
        wait_timeout_ms: Optional[int] = None,
    ) -> ActionResult:
        """Perform search query via search engine or current page search field."""
        ...

    @abstractmethod
    async def login(
        self,
        url: str,
        username: str,
        password: str,
        username_selector: str = "input[type='text'], input[type='email'], input[name='username']",
        password_selector: str = "input[type='password'], input[name='password']",
        submit_selector: Optional[str] = "button[type='submit'], input[type='submit']",
        wait_for_selector: Optional[str] = None,
        cookies_file: Optional[Union[str, Path]] = None,
        timeout_ms: Optional[int] = None,
    ) -> ActionResult:
        """Perform login flow with optional persistent session cookie caching."""
        ...

    @abstractmethod
    async def screenshot(
        self,
        path: Optional[Union[str, Path]] = None,
        full_page: bool = False,
        selector: Optional[str] = None,
        quality: Optional[int] = None,
    ) -> bytes:
        """Capture viewport, full page, or specific element screenshot."""
        ...

    @abstractmethod
    async def download_file(
        self,
        url_or_selector: str,
        destination_path: Union[str, Path],
        timeout_ms: Optional[int] = None,
    ) -> Path:
        """Download a file directly via URL or by clicking a download trigger."""
        ...

    @abstractmethod
    async def form_filling(
        self,
        fields: Mapping[str, Any],
        submit_selector: Optional[str] = None,
        wait_after_submit_ms: int = 2000,
    ) -> ActionResult:
        """Fill multiple form inputs (text, select, radio, checkbox, file) and submit."""
        ...

    @abstractmethod
    async def execute_script(self, script: str, *args: Any) -> Any:
        """Execute arbitrary JavaScript in page context and return result."""
        ...

    @abstractmethod
    async def get_content(self) -> str:
        """Retrieve the current HTML content of the page."""
        ...

    @abstractmethod
    async def get_page_source(self) -> str:
        """Alias for get_content."""
        ...

    @abstractmethod
    async def get_text(self, selector: str, default: str = "") -> str:
        """Extract inner text from element matching selector."""
        ...

    @abstractmethod
    async def get_attribute(
        self, selector: str, attribute: str
    ) -> Optional[str]:
        """Extract attribute value from element matching selector."""
        ...

    @abstractmethod
    async def click(
        self,
        selector: str,
        delay_ms: Optional[float] = None,
        timeout_ms: Optional[int] = None,
    ) -> ActionResult:
        """Click element matching selector."""
        ...

    @abstractmethod
    async def type_text(
        self,
        selector: str,
        text: str,
        delay_ms: Optional[float] = None,
        clear_first: bool = True,
    ) -> ActionResult:
        """Type text into element matching selector."""
        ...

    @abstractmethod
    async def press_key(self, key: str) -> ActionResult:
        """Press keyboard key (e.g. 'Enter', 'Tab', 'Escape')."""
        ...

    @abstractmethod
    async def wait_for_selector(
        self,
        selector: str,
        state: str = "visible",
        timeout_ms: Optional[int] = None,
    ) -> ActionResult:
        """Wait for element matching selector to achieve desired state."""
        ...

    @abstractmethod
    async def wait_for_url(
        self,
        url_pattern: Union[str, Pattern],
        timeout_ms: Optional[int] = None,
    ) -> ActionResult:
        """Wait for page URL to match pattern or substring."""
        ...

    @abstractmethod
    async def wait_for_function(
        self,
        js_expr: str,
        timeout_ms: Optional[int] = None,
        polling_ms: int = 100,
    ) -> ActionResult:
        """Wait until custom JavaScript expression evaluates to truthy."""
        ...

    @abstractmethod
    async def wait_random(
        self, min_seconds: float = 0.5, max_seconds: float = 2.0
    ) -> None:
        """Pause execution for a random duration to mimic human pauses."""
        ...

    @abstractmethod
    async def get_cookies(self) -> List[CookieItem]:
        """Retrieve all active cookies in current browser session."""
        ...

    @abstractmethod
    async def set_cookies(
        self, cookies: Sequence[Union[CookieItem, Dict[str, Any]]]
    ) -> None:
        """Add cookies into current session context."""
        ...

    @abstractmethod
    async def clear_cookies(self) -> None:
        """Remove all cookies from session context."""
        ...

    @abstractmethod
    async def save_cookies(self, file_path: Union[str, Path]) -> Path:
        """Export session cookies to a JSON file."""
        ...

    @abstractmethod
    async def load_cookies(self, file_path: Union[str, Path]) -> List[CookieItem]:
        """Load session cookies from a JSON file into current session."""
        ...

    @abstractmethod
    async def get_current_url(self) -> str:
        """Get the current page URL."""
        ...

    @abstractmethod
    async def get_title(self) -> str:
        """Get the current page title."""
        ...


# ---------------------------------------------------------------------------
# Playwright Backend Implementation (Async Primary)
# ---------------------------------------------------------------------------


class PlaywrightBackend(BaseDriverBackend):
    """Primary asynchronous driver backend utilizing Playwright."""

    def __init__(self, config: BrowserConfig) -> None:
        super().__init__(config)
        if not PLAYWRIGHT_AVAILABLE:
            raise ImportError(
                "playwright is not installed. Install via 'pip install playwright' and run 'playwright install'."
            )
        self._pw: Optional[AsyncPlaywright] = None
        self._browser: Optional[PlaywrightBrowser] = None
        self._context: Optional[PlaywrightContext] = None
        self._page: Optional[PlaywrightPage] = None

    async def start(self) -> None:
        """Start Playwright browser and configure context."""
        t0 = time.perf_counter()
        logger.info(
            f"Initializing Playwright ({self.config.engine.value}, headless={self.config.headless})..."
        )
        self._pw = await async_playwright().start()

        # Resolve engine
        engine_name = self.config.engine.value.lower()
        if engine_name in ("firefox",):
            browser_type = self._pw.firefox
        elif engine_name in ("webkit",):
            browser_type = self._pw.webkit
        else:
            browser_type = self._pw.chromium

        # Launch arguments
        launch_args: List[str] = [
            "--no-sandbox",
            "--disable-dev-shm-usage",
            "--disable-infobars",
            f"--window-size={self.config.viewport.width},{self.config.viewport.height}",
        ]
        if self.config.anti_detection:
            launch_args.extend(
                [
                    "--disable-blink-features=AutomationControlled",
                    "--disable-features=IsolateOrigins,site-per-process",
                ]
            )
        launch_args.extend(self.config.extra_args)

        proxy_dict = (
            self.config.proxy.to_playwright_dict()
            if self.config.proxy
            else None
        )

        user_agent = self.config.get_effective_user_agent()
        download_dir = str(self.config.get_effective_download_dir())

        launch_kwargs: Dict[str, Any] = {
            "headless": self.config.headless,
            "args": launch_args,
            "slow_mo": self.config.slow_mo_ms,
        }
        if proxy_dict:
            launch_kwargs["proxy"] = proxy_dict

        if self.config.user_data_dir:
            # Persistent context mode
            self._context = await browser_type.launch_persistent_context(
                user_data_dir=str(self.config.user_data_dir),
                viewport={
                    "width": self.config.viewport.width,
                    "height": self.config.viewport.height,
                },
                user_agent=user_agent,
                locale=self.config.locale,
                timezone_id=self.config.timezone_id,
                geolocation=self.config.geolocation,
                permissions=self.config.permissions,
                ignore_https_errors=self.config.ignore_https_errors,
                accept_downloads=True,
                downloads_path=download_dir,
                **launch_kwargs,
            )
            self._page = (
                self._context.pages[0]
                if self._context.pages
                else await self._context.new_page()
            )
        else:
            self._browser = await browser_type.launch(**launch_kwargs)
            self._context = await self._browser.new_context(
                viewport={
                    "width": self.config.viewport.width,
                    "height": self.config.viewport.height,
                },
                user_agent=user_agent,
                locale=self.config.locale,
                timezone_id=self.config.timezone_id,
                geolocation=self.config.geolocation,
                permissions=self.config.permissions,
                ignore_https_errors=self.config.ignore_https_errors,
                accept_downloads=True,
            )
            self._page = await self._context.new_page()

        # Configure timeouts
        self._page.set_default_timeout(self.config.timeout_ms)
        self._page.set_default_navigation_timeout(
            self.config.navigation_timeout_ms
        )

        # Inject stealth scripts
        if self.config.anti_detection:
            await self._context.add_init_script(STEALTH_EVASION_JS)
            for custom_script in self.config.stealth_scripts:
                await self._context.add_init_script(custom_script)

        self._is_running = True
        elapsed = (time.perf_counter() - t0) * 1000.0
        logger.info(f"Playwright backend successfully started in {elapsed:.1f}ms")

    async def stop(self) -> None:
        """Close browser context and disconnect Playwright."""
        if not self._is_running:
            return
        logger.info("Stopping Playwright browser backend...")
        try:
            if self._page and not self._page.is_closed():
                await self._page.close()
        except Exception as e:
            logger.debug(f"Error closing page: {e}")

        try:
            if self._context:
                await self._context.close()
        except Exception as e:
            logger.debug(f"Error closing context: {e}")

        try:
            if self._browser:
                await self._browser.close()
        except Exception as e:
            logger.debug(f"Error closing browser: {e}")

        try:
            if self._pw:
                await self._pw.stop()
        except Exception as e:
            logger.debug(f"Error stopping playwright instance: {e}")

        self._is_running = False
        self._page = None
        self._context = None
        self._browser = None
        self._pw = None

    def _ensure_active(self) -> PlaywrightPage:
        if not self._is_running or not self._page:
            raise RuntimeError(
                "Browser is not running. Please call await driver.start() first."
            )
        return self._page

    async def navigate(
        self,
        url: str,
        wait_until: str = "load",
        timeout_ms: Optional[int] = None,
    ) -> ActionResult:
        page = self._ensure_active()
        t0 = time.perf_counter()
        to = timeout_ms or self.config.navigation_timeout_ms
        try:
            # Normalize wait_until for Playwright ('commit' | 'domcontentloaded' | 'load' | 'networkidle')
            valid_waits = {"load", "domcontentloaded", "networkidle", "commit"}
            effective_wait = (
                wait_until if wait_until in valid_waits else "load"
            )
            response = await page.goto(
                url, wait_until=effective_wait, timeout=to  # type: ignore
            )
            status = response.status if response else 200
            elapsed = (time.perf_counter() - t0) * 1000.0
            return ActionResult(
                success=True,
                data={"status": status, "url": page.url},
                elapsed_ms=elapsed,
                url=page.url,
            )
        except Exception as exc:
            elapsed = (time.perf_counter() - t0) * 1000.0
            logger.error(f"Navigation to '{url}' failed: {exc}")
            return ActionResult(
                success=False,
                error=str(exc),
                elapsed_ms=elapsed,
                url=page.url if page else None,
            )

    async def search(
        self,
        query: str,
        search_engine_url: str = "https://duckduckgo.com",
        input_selector: Optional[str] = None,
        submit_selector: Optional[str] = None,
        wait_timeout_ms: Optional[int] = None,
    ) -> ActionResult:
        page = self._ensure_active()
        t0 = time.perf_counter()
        timeout = wait_timeout_ms or self.config.timeout_ms

        try:
            # If current URL does not contain search engine, navigate there
            if search_engine_url and search_engine_url not in page.url:
                await self.navigate(search_engine_url, timeout_ms=timeout)

            # Standard search box selectors if unspecified
            candidates = [
                input_selector,
                "input[name='q']",
                "input[name='query']",
                "input[name='search']",
                "input[type='search']",
                "textarea[name='q']",
                "#search",
                "#searchbox",
                "input[title='Search']",
            ]
            selector_used = None
            for sel in candidates:
                if sel and await page.is_visible(sel):
                    selector_used = sel
                    break

            if not selector_used:
                # Wait for any first candidate
                for sel in [c for c in candidates if c]:
                    try:
                        await page.wait_for_selector(
                            sel, state="visible", timeout=2000
                        )
                        selector_used = sel
                        break
                    except Exception:
                        continue

            if not selector_used:
                raise NoSuchElementException(
                    "Could not locate an active search input field."
                )

            # Type search query with humanized delay
            await self.type_text(selector_used, query, clear_first=True)
            await self.wait_random(0.2, 0.5)

            # Submit search
            if submit_selector and await page.is_visible(submit_selector):
                await page.click(submit_selector)
            else:
                await page.keyboard.press("Enter")

            # Wait for search results
            try:
                await page.wait_for_load_state("domcontentloaded", timeout=timeout)
            except Exception:
                pass

            elapsed = (time.perf_counter() - t0) * 1000.0
            return ActionResult(
                success=True,
                data={"query": query, "url": page.url},
                elapsed_ms=elapsed,
                url=page.url,
            )
        except Exception as exc:
            elapsed = (time.perf_counter() - t0) * 1000.0
            logger.error(f"Search failed for '{query}': {exc}")
            return ActionResult(
                success=False, error=str(exc), elapsed_ms=elapsed, url=page.url
            )

    async def login(
        self,
        url: str,
        username: str,
        password: str,
        username_selector: str = "input[type='text'], input[type='email'], input[name='username']",
        password_selector: str = "input[type='password'], input[name='password']",
        submit_selector: Optional[str] = "button[type='submit'], input[type='submit']",
        wait_for_selector: Optional[str] = None,
        cookies_file: Optional[Union[str, Path]] = None,
        timeout_ms: Optional[int] = None,
    ) -> ActionResult:
        page = self._ensure_active()
        t0 = time.perf_counter()
        to = timeout_ms or self.config.timeout_ms

        try:
            # 1. Check if persistent cookies file exists; attempt session restoration
            if cookies_file and Path(cookies_file).exists():
                logger.info(
                    f"Loading cached cookies for login bypass from {cookies_file}"
                )
                await self.load_cookies(cookies_file)
                await self.navigate(url, timeout_ms=to)
                if wait_for_selector:
                    try:
                        await page.wait_for_selector(
                            wait_for_selector, state="visible", timeout=3000
                        )
                        logger.info("Session restored successfully via cookies.")
                        elapsed = (time.perf_counter() - t0) * 1000.0
                        return ActionResult(
                            success=True,
                            data={"method": "cookies_restored"},
                            elapsed_ms=elapsed,
                            url=page.url,
                        )
                    except Exception:
                        logger.info(
                            "Cached cookies expired; proceeding with credentials login."
                        )

            # 2. Fresh login navigation
            await self.navigate(url, timeout_ms=to)

            # Wait for username input
            await page.wait_for_selector(
                username_selector, state="visible", timeout=to
            )
            await self.type_text(username_selector, username, clear_first=True)
            await self.wait_random(0.2, 0.5)

            # Wait for password input
            await page.wait_for_selector(
                password_selector, state="visible", timeout=to
            )
            await self.type_text(password_selector, password, clear_first=True)
            await self.wait_random(0.3, 0.7)

            # Submit
            if submit_selector and await page.is_visible(submit_selector):
                await page.click(submit_selector)
            else:
                await page.keyboard.press("Enter")

            # Wait for condition indicating successful login
            if wait_for_selector:
                await page.wait_for_selector(
                    wait_for_selector, state="visible", timeout=to
                )
            else:
                await page.wait_for_load_state("networkidle", timeout=to)

            # Save cookies if file specified
            if cookies_file:
                await self.save_cookies(cookies_file)

            elapsed = (time.perf_counter() - t0) * 1000.0
            return ActionResult(
                success=True,
                data={"url": page.url},
                elapsed_ms=elapsed,
                url=page.url,
            )
        except Exception as exc:
            elapsed = (time.perf_counter() - t0) * 1000.0
            logger.error(f"Login failed: {exc}")
            return ActionResult(
                success=False, error=str(exc), elapsed_ms=elapsed, url=page.url
            )

    async def screenshot(
        self,
        path: Optional[Union[str, Path]] = None,
        full_page: bool = False,
        selector: Optional[str] = None,
        quality: Optional[int] = None,
    ) -> bytes:
        page = self._ensure_active()
        kwargs: Dict[str, Any] = {}
        if path:
            p = Path(path)
            p.parent.mkdir(parents=True, exist_ok=True)
            kwargs["path"] = str(p)
            if p.suffix.lower() in (".jpg", ".jpeg"):
                kwargs["type"] = "jpeg"
                if quality:
                    kwargs["quality"] = quality
            else:
                kwargs["type"] = "png"
        else:
            kwargs["type"] = "png"

        if selector:
            element = await page.wait_for_selector(
                selector, state="visible", timeout=self.config.timeout_ms
            )
            if not element:
                raise NoSuchElementException(
                    f"Element for screenshot '{selector}' not found."
                )
            return await element.screenshot(**kwargs)
        else:
            kwargs["full_page"] = full_page
            return await page.screenshot(**kwargs)

    async def download_file(
        self,
        url_or_selector: str,
        destination_path: Union[str, Path],
        timeout_ms: Optional[int] = None,
    ) -> Path:
        page = self._ensure_active()
        dest = Path(destination_path)
        dest.parent.mkdir(parents=True, exist_ok=True)
        to = timeout_ms or self.config.timeout_ms

        # Direct HTTP URL download preserving context session and cookies
        if (
            url_or_selector.startswith("http://")
            or url_or_selector.startswith("https://")
        ):
            logger.info(
                f"Directly downloading URL {url_or_selector} via browser context request API..."
            )
            response = await self._context.request.get(
                url_or_selector, timeout=to
            )
            if not response.ok:
                raise RuntimeError(
                    f"Download HTTP request failed with status {response.status}: {response.status_text}"
                )
            body = await response.body()
            dest.write_bytes(body)
            logger.info(
                f"Saved downloaded file ({len(body)} bytes) to {dest}"
            )
            return dest

        # Element click download trigger
        logger.info(
            f"Triggering file download by clicking selector '{url_or_selector}'..."
        )
        async with page.expect_download(timeout=to) as download_info:
            await page.click(url_or_selector)
        download = await download_info.value
        await download.save_as(str(dest))
        logger.info(f"Saved downloaded file from browser event to {dest}")
        return dest

    async def form_filling(
        self,
        fields: Mapping[str, Any],
        submit_selector: Optional[str] = None,
        wait_after_submit_ms: int = 2000,
    ) -> ActionResult:
        page = self._ensure_active()
        t0 = time.perf_counter()

        try:
            for selector, value in fields.items():
                element = await page.wait_for_selector(
                    selector, state="visible", timeout=self.config.timeout_ms
                )
                if not element:
                    continue

                tag_name = await element.evaluate(
                    "el => el.tagName.toLowerCase()"
                )
                input_type = await element.evaluate(
                    "el => (el.type || '').toLowerCase()"
                )

                if tag_name == "select":
                    if isinstance(value, (list, tuple)):
                        await element.select_option(
                            [{"value": str(v)} for v in value]
                        )
                    else:
                        await element.select_option(value=str(value))
                elif input_type in ("checkbox", "radio"):
                    should_check = bool(value)
                    is_checked = await element.is_checked()
                    if should_check != is_checked:
                        await element.click()
                elif input_type == "file":
                    file_path = (
                        [str(v) for v in value]
                        if isinstance(value, (list, tuple))
                        else str(value)
                    )
                    await element.set_input_files(file_path)
                else:
                    await self.type_text(selector, str(value), clear_first=True)

                if self.config.humanize_actions:
                    await self.wait_random(0.1, 0.3)

            if submit_selector:
                await page.click(submit_selector)
                if wait_after_submit_ms > 0:
                    await asyncio.sleep(wait_after_submit_ms / 1000.0)

            elapsed = (time.perf_counter() - t0) * 1000.0
            return ActionResult(
                success=True,
                data={"fields_filled": len(fields)},
                elapsed_ms=elapsed,
                url=page.url,
            )
        except Exception as exc:
            elapsed = (time.perf_counter() - t0) * 1000.0
            logger.error(f"Form filling failed: {exc}")
            return ActionResult(
                success=False, error=str(exc), elapsed_ms=elapsed, url=page.url
            )

    async def execute_script(self, script: str, *args: Any) -> Any:
        page = self._ensure_active()
        return await page.evaluate(script, *args)

    async def get_content(self) -> str:
        page = self._ensure_active()
        return await page.content()

    async def get_page_source(self) -> str:
        return await self.get_content()

    async def get_text(self, selector: str, default: str = "") -> str:
        page = self._ensure_active()
        try:
            elem = await page.wait_for_selector(
                selector, state="attached", timeout=self.config.timeout_ms
            )
            if elem:
                txt = await elem.inner_text()
                return txt.strip()
        except Exception:
            pass
        return default

    async def get_attribute(
        self, selector: str, attribute: str
    ) -> Optional[str]:
        page = self._ensure_active()
        try:
            elem = await page.wait_for_selector(
                selector, state="attached", timeout=self.config.timeout_ms
            )
            if elem:
                return await elem.get_attribute(attribute)
        except Exception:
            pass
        return None

    async def click(
        self,
        selector: str,
        delay_ms: Optional[float] = None,
        timeout_ms: Optional[int] = None,
    ) -> ActionResult:
        page = self._ensure_active()
        t0 = time.perf_counter()
        to = timeout_ms or self.config.timeout_ms
        try:
            if self.config.humanize_actions:
                await self.wait_random(0.05, 0.15)
            await page.click(selector, delay=delay_ms, timeout=to)
            elapsed = (time.perf_counter() - t0) * 1000.0
            return ActionResult(
                success=True, elapsed_ms=elapsed, url=page.url
            )
        except Exception as exc:
            elapsed = (time.perf_counter() - t0) * 1000.0
            return ActionResult(
                success=False, error=str(exc), elapsed_ms=elapsed, url=page.url
            )

    async def type_text(
        self,
        selector: str,
        text: str,
        delay_ms: Optional[float] = None,
        clear_first: bool = True,
    ) -> ActionResult:
        page = self._ensure_active()
        t0 = time.perf_counter()
        try:
            if clear_first:
                await page.fill(selector, "")

            if self.config.humanize_actions or delay_ms:
                # Type characters with randomized delays
                for ch in text:
                    await page.type(
                        selector,
                        ch,
                        delay=delay_ms or random.uniform(25, 80),
                    )
            else:
                await page.fill(selector, text)

            elapsed = (time.perf_counter() - t0) * 1000.0
            return ActionResult(
                success=True, elapsed_ms=elapsed, url=page.url
            )
        except Exception as exc:
            elapsed = (time.perf_counter() - t0) * 1000.0
            return ActionResult(
                success=False, error=str(exc), elapsed_ms=elapsed, url=page.url
            )

    async def press_key(self, key: str) -> ActionResult:
        page = self._ensure_active()
        t0 = time.perf_counter()
        try:
            await page.keyboard.press(key)
            elapsed = (time.perf_counter() - t0) * 1000.0
            return ActionResult(
                success=True, elapsed_ms=elapsed, url=page.url
            )
        except Exception as exc:
            elapsed = (time.perf_counter() - t0) * 1000.0
            return ActionResult(
                success=False, error=str(exc), elapsed_ms=elapsed, url=page.url
            )

    async def wait_for_selector(
        self,
        selector: str,
        state: str = "visible",
        timeout_ms: Optional[int] = None,
    ) -> ActionResult:
        page = self._ensure_active()
        t0 = time.perf_counter()
        to = timeout_ms or self.config.timeout_ms
        try:
            elem = await page.wait_for_selector(
                selector, state=state, timeout=to  # type: ignore
            )
            elapsed = (time.perf_counter() - t0) * 1000.0
            return ActionResult(
                success=elem is not None, elapsed_ms=elapsed, url=page.url
            )
        except Exception as exc:
            elapsed = (time.perf_counter() - t0) * 1000.0
            return ActionResult(
                success=False, error=str(exc), elapsed_ms=elapsed, url=page.url
            )

    async def wait_for_url(
        self,
        url_pattern: Union[str, Pattern],
        timeout_ms: Optional[int] = None,
    ) -> ActionResult:
        page = self._ensure_active()
        t0 = time.perf_counter()
        to = timeout_ms or self.config.navigation_timeout_ms
        try:
            await page.wait_for_url(url_pattern, timeout=to)
            elapsed = (time.perf_counter() - t0) * 1000.0
            return ActionResult(
                success=True, elapsed_ms=elapsed, url=page.url
            )
        except Exception as exc:
            elapsed = (time.perf_counter() - t0) * 1000.0
            return ActionResult(
                success=False, error=str(exc), elapsed_ms=elapsed, url=page.url
            )

    async def wait_for_function(
        self,
        js_expr: str,
        timeout_ms: Optional[int] = None,
        polling_ms: int = 100,
    ) -> ActionResult:
        page = self._ensure_active()
        t0 = time.perf_counter()
        to = timeout_ms or self.config.timeout_ms
        try:
            await page.wait_for_function(
                js_expr, polling=polling_ms, timeout=to
            )
            elapsed = (time.perf_counter() - t0) * 1000.0
            return ActionResult(
                success=True, elapsed_ms=elapsed, url=page.url
            )
        except Exception as exc:
            elapsed = (time.perf_counter() - t0) * 1000.0
            return ActionResult(
                success=False, error=str(exc), elapsed_ms=elapsed, url=page.url
            )

    async def wait_random(
        self, min_seconds: float = 0.5, max_seconds: float = 2.0
    ) -> None:
        duration = random.uniform(min_seconds, max_seconds)
        await asyncio.sleep(duration)

    async def get_cookies(self) -> List[CookieItem]:
        if not self._context:
            return []
        raw = await self._context.cookies()
        return [CookieItem.from_dict(c) for c in raw]

    async def set_cookies(
        self, cookies: Sequence[Union[CookieItem, Dict[str, Any]]]
    ) -> None:
        if not self._context:
            return
        clean: List[Dict[str, Any]] = []
        for c in cookies:
            if isinstance(c, CookieItem):
                clean.append(c.to_dict())
            else:
                clean.append(CookieItem.from_dict(c).to_dict())
        await self._context.add_cookies(clean)

    async def clear_cookies(self) -> None:
        if self._context:
            await self._context.clear_cookies()

    async def save_cookies(self, file_path: Union[str, Path]) -> Path:
        cookies = await self.get_cookies()
        p = Path(file_path)
        p.parent.mkdir(parents=True, exist_ok=True)
        data = [c.to_dict() for c in cookies]
        p.write_text(json.dumps(data, indent=2), encoding="utf-8")
        logger.info(f"Saved {len(cookies)} cookies to {p}")
        return p

    async def load_cookies(self, file_path: Union[str, Path]) -> List[CookieItem]:
        p = Path(file_path)
        if not p.exists():
            return []
        content = p.read_text(encoding="utf-8")
        raw = json.loads(content)
        items = [CookieItem.from_dict(item) for item in raw]
        await self.set_cookies(items)
        logger.info(f"Loaded {len(items)} cookies from {p}")
        return items

    async def get_current_url(self) -> str:
        page = self._ensure_active()
        return page.url

    async def get_title(self) -> str:
        page = self._ensure_active()
        return await page.title()


# ---------------------------------------------------------------------------
# Selenium Backend Implementation (Fallback Engine)
# ---------------------------------------------------------------------------


class SeleniumBackend(BaseDriverBackend):
    """Fallback driver backend utilizing Selenium WebDriver with async bridges."""

    def __init__(self, config: BrowserConfig) -> None:
        super().__init__(config)
        if not SELENIUM_AVAILABLE:
            raise ImportError(
                "selenium is not installed. Install via 'pip install selenium'."
            )
        self._driver: Optional[webdriver.Remote] = None

    def _sync_start(self) -> None:
        logger.info(
            f"Initializing Selenium fallback ({self.config.engine.value}, headless={self.config.headless})..."
        )
        engine_name = self.config.engine.value.lower()
        ua = self.config.get_effective_user_agent()
        download_dir = str(self.config.get_effective_download_dir())

        if engine_name in ("firefox",):
            opts = FirefoxOptions()
            if self.config.headless:
                opts.add_argument("-headless")
            opts.set_preference("general.useragent.override", ua)
            opts.set_preference("browser.download.folderList", 2)
            opts.set_preference("browser.download.dir", download_dir)
            opts.set_preference(
                "browser.helperApps.neverAsk.saveToDisk",
                "application/octet-stream,application/pdf,application/zip",
            )
            if self.config.proxy:
                # Basic Firefox SOCKS/HTTP proxy preference
                server = self.config.proxy.server.replace("http://", "").replace(
                    "https://", ""
                )
                host, _, port = server.partition(":")
                opts.set_preference("network.proxy.type", 1)
                opts.set_preference("network.proxy.http", host)
                opts.set_preference("network.proxy.http_port", int(port or 80))
            self._driver = webdriver.Firefox(options=opts)
        elif engine_name in ("edge",):
            opts = EdgeOptions()
            if self.config.headless:
                opts.add_argument("--headless=new")
            opts.add_argument(f"--user-agent={ua}")
            opts.add_argument(
                f"--window-size={self.config.viewport.width},{self.config.viewport.height}"
            )
            if self.config.proxy:
                opts.add_argument(self.config.proxy.to_selenium_arg())
            self._driver = webdriver.Edge(options=opts)
        else:
            # Default to Chrome / Chromium
            opts = ChromeOptions()
            if self.config.headless:
                opts.add_argument("--headless=new")
            opts.add_argument(f"--user-agent={ua}")
            opts.add_argument(
                f"--window-size={self.config.viewport.width},{self.config.viewport.height}"
            )
            opts.add_argument("--no-sandbox")
            opts.add_argument("--disable-dev-shm-usage")
            opts.add_argument("--disable-infobars")

            if self.config.anti_detection:
                opts.add_argument("--disable-blink-features=AutomationControlled")
                opts.add_experimental_option(
                    "excludeSwitches", ["enable-automation"]
                )
                opts.add_experimental_option("useAutomationExtension", False)

            # Download prefs
            prefs = {
                "download.default_directory": download_dir,
                "download.prompt_for_download": False,
                "download.directory_upgrade": True,
                "safebrowsing.enabled": True,
                "plugins.always_open_pdf_externally": True,
            }
            opts.add_experimental_option("prefs", prefs)

            if self.config.proxy:
                opts.add_argument(self.config.proxy.to_selenium_arg())

            for arg in self.config.extra_args:
                opts.add_argument(arg)

            self._driver = webdriver.Chrome(options=opts)

            # Inject CDP stealth scripts for Chromium
            if self.config.anti_detection:
                try:
                    self._driver.execute_cdp_cmd(
                        "Page.addScriptToEvaluateOnNewDocument",
                        {"source": STEALTH_EVASION_JS},
                    )
                except Exception as e:
                    logger.debug(f"CDP stealth script injection note: {e}")

        self._driver.set_page_load_timeout(
            self.config.navigation_timeout_ms / 1000.0
        )
        self._driver.implicitly_wait(self.config.timeout_ms / 1000.0)
        self._is_running = True
        logger.info("Selenium fallback driver initialized successfully.")

    async def start(self) -> None:
        await asyncio.to_thread(self._sync_start)

    def _sync_stop(self) -> None:
        if self._driver:
            try:
                self._driver.quit()
            except Exception as e:
                logger.debug(f"Error terminating Selenium driver: {e}")
            self._driver = None
        self._is_running = False

    async def stop(self) -> None:
        await asyncio.to_thread(self._sync_stop)

    def _ensure_active(self) -> webdriver.Remote:
        if not self._is_running or not self._driver:
            raise RuntimeError(
                "Selenium driver is not active. Call await driver.start() first."
            )
        return self._driver

    def _sync_navigate(self, url: str) -> ActionResult:
        d = self._ensure_active()
        t0 = time.perf_counter()
        try:
            d.get(url)
            elapsed = (time.perf_counter() - t0) * 1000.0
            return ActionResult(
                success=True,
                data={"url": d.current_url},
                elapsed_ms=elapsed,
                url=d.current_url,
            )
        except Exception as e:
            elapsed = (time.perf_counter() - t0) * 1000.0
            return ActionResult(
                success=False,
                error=str(e),
                elapsed_ms=elapsed,
                url=d.current_url if d else None,
            )

    async def navigate(
        self,
        url: str,
        wait_until: str = "load",
        timeout_ms: Optional[int] = None,
    ) -> ActionResult:
        return await asyncio.to_thread(self._sync_navigate, url)

    def _sync_search(
        self,
        query: str,
        search_engine_url: str,
        input_selector: Optional[str],
        submit_selector: Optional[str],
    ) -> ActionResult:
        d = self._ensure_active()
        t0 = time.perf_counter()
        try:
            if search_engine_url and search_engine_url not in d.current_url:
                d.get(search_engine_url)

            candidates = [
                input_selector,
                "input[name='q']",
                "input[name='query']",
                "input[name='search']",
                "input[type='search']",
                "textarea[name='q']",
                "#search",
                "#searchbox",
            ]
            field_elem = None
            for sel in [c for c in candidates if c]:
                try:
                    elems = d.find_elements(By.CSS_SELECTOR, sel)
                    if elems and elems[0].is_displayed():
                        field_elem = elems[0]
                        break
                except Exception:
                    continue

            if not field_elem:
                raise NoSuchElementException("No search input found.")

            field_elem.clear()
            for ch in query:
                field_elem.send_keys(ch)
                if self.config.humanize_actions:
                    time.sleep(random.uniform(0.02, 0.08))

            if submit_selector:
                submits = d.find_elements(By.CSS_SELECTOR, submit_selector)
                if submits and submits[0].is_displayed():
                    submits[0].click()
                else:
                    field_elem.send_keys(Keys.ENTER)
            else:
                field_elem.send_keys(Keys.ENTER)

            time.sleep(1.0)
            elapsed = (time.perf_counter() - t0) * 1000.0
            return ActionResult(
                success=True,
                data={"url": d.current_url},
                elapsed_ms=elapsed,
                url=d.current_url,
            )
        except Exception as e:
            elapsed = (time.perf_counter() - t0) * 1000.0
            return ActionResult(
                success=False, error=str(e), elapsed_ms=elapsed, url=d.current_url
            )

    async def search(
        self,
        query: str,
        search_engine_url: str = "https://duckduckgo.com",
        input_selector: Optional[str] = None,
        submit_selector: Optional[str] = None,
        wait_timeout_ms: Optional[int] = None,
    ) -> ActionResult:
        return await asyncio.to_thread(
            self._sync_search,
            query,
            search_engine_url,
            input_selector,
            submit_selector,
        )

    def _sync_login(
        self,
        url: str,
        username: str,
        password: str,
        username_selector: str,
        password_selector: str,
        submit_selector: Optional[str],
        wait_for_selector: Optional[str],
        cookies_file: Optional[Union[str, Path]],
    ) -> ActionResult:
        d = self._ensure_active()
        t0 = time.perf_counter()
        try:
            d.get(url)
            # Fill username
            u_elem = WebDriverWait(
                d, self.config.timeout_ms / 1000.0
            ).until(
                EC.visibility_of_element_located(
                    (By.CSS_SELECTOR, username_selector)
                )
            )
            u_elem.clear()
            for ch in username:
                u_elem.send_keys(ch)
                if self.config.humanize_actions:
                    time.sleep(random.uniform(0.02, 0.06))

            # Fill password
            p_elem = WebDriverWait(
                d, self.config.timeout_ms / 1000.0
            ).until(
                EC.visibility_of_element_located(
                    (By.CSS_SELECTOR, password_selector)
                )
            )
            p_elem.clear()
            for ch in password:
                p_elem.send_keys(ch)
                if self.config.humanize_actions:
                    time.sleep(random.uniform(0.02, 0.06))

            # Submit
            if submit_selector:
                s_elem = d.find_elements(By.CSS_SELECTOR, submit_selector)
                if s_elem and s_elem[0].is_displayed():
                    s_elem[0].click()
                else:
                    p_elem.send_keys(Keys.ENTER)
            else:
                p_elem.send_keys(Keys.ENTER)

            if wait_for_selector:
                WebDriverWait(d, self.config.timeout_ms / 1000.0).until(
                    EC.presence_of_element_located(
                        (By.CSS_SELECTOR, wait_for_selector)
                    )
                )
            else:
                time.sleep(2.0)

            if cookies_file:
                cookies = d.get_cookies()
                p = Path(cookies_file)
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(json.dumps(cookies, indent=2), encoding="utf-8")

            elapsed = (time.perf_counter() - t0) * 1000.0
            return ActionResult(
                success=True,
                data={"url": d.current_url},
                elapsed_ms=elapsed,
                url=d.current_url,
            )
        except Exception as e:
            elapsed = (time.perf_counter() - t0) * 1000.0
            return ActionResult(
                success=False, error=str(e), elapsed_ms=elapsed, url=d.current_url
            )

    async def login(
        self,
        url: str,
        username: str,
        password: str,
        username_selector: str = "input[type='text'], input[type='email'], input[name='username']",
        password_selector: str = "input[type='password'], input[name='password']",
        submit_selector: Optional[str] = "button[type='submit'], input[type='submit']",
        wait_for_selector: Optional[str] = None,
        cookies_file: Optional[Union[str, Path]] = None,
        timeout_ms: Optional[int] = None,
    ) -> ActionResult:
        return await asyncio.to_thread(
            self._sync_login,
            url,
            username,
            password,
            username_selector,
            password_selector,
            submit_selector,
            wait_for_selector,
            cookies_file,
        )

    def _sync_screenshot(
        self,
        path: Optional[Union[str, Path]],
        full_page: bool,
        selector: Optional[str],
    ) -> bytes:
        d = self._ensure_active()
        if selector:
            elem = d.find_element(By.CSS_SELECTOR, selector)
            raw = elem.screenshot_as_png
        else:
            raw = d.get_screenshot_as_png()

        if path:
            p = Path(path)
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(raw)
        return raw

    async def screenshot(
        self,
        path: Optional[Union[str, Path]] = None,
        full_page: bool = False,
        selector: Optional[str] = None,
        quality: Optional[int] = None,
    ) -> bytes:
        return await asyncio.to_thread(
            self._sync_screenshot, path, full_page, selector
        )

    def _sync_download(
        self, url_or_selector: str, destination_path: Union[str, Path]
    ) -> Path:
        d = self._ensure_active()
        dest = Path(destination_path)
        dest.parent.mkdir(parents=True, exist_ok=True)

        if url_or_selector.startswith("http://") or url_or_selector.startswith(
            "https://"
        ):
            import urllib.request

            req = urllib.request.Request(
                url_or_selector,
                headers={"User-Agent": self.config.get_effective_user_agent()},
            )
            # Pass cookies
            cookie_hdr = "; ".join(
                [f"{c['name']}={c['value']}" for c in d.get_cookies()]
            )
            if cookie_hdr:
                req.add_header("Cookie", cookie_hdr)
            with urllib.request.urlopen(req) as resp, open(dest, "wb") as out:
                out.write(resp.read())
            return dest
        else:
            elem = d.find_element(By.CSS_SELECTOR, url_or_selector)
            elem.click()
            time.sleep(2.0)
            return dest

    async def download_file(
        self,
        url_or_selector: str,
        destination_path: Union[str, Path],
        timeout_ms: Optional[int] = None,
    ) -> Path:
        return await asyncio.to_thread(
            self._sync_download, url_or_selector, destination_path
        )

    def _sync_form_filling(
        self,
        fields: Mapping[str, Any],
        submit_selector: Optional[str],
        wait_after_submit_ms: int,
    ) -> ActionResult:
        d = self._ensure_active()
        t0 = time.perf_counter()
        try:
            for selector, value in fields.items():
                elem = WebDriverWait(
                    d, self.config.timeout_ms / 1000.0
                ).until(
                    EC.presence_of_element_located((By.CSS_SELECTOR, selector))
                )
                tag = elem.tag_name.lower()
                itype = (elem.get_attribute("type") or "").lower()

                if tag == "select":
                    sel_obj = Select(elem)
                    sel_obj.select_by_value(str(value))
                elif itype in ("checkbox", "radio"):
                    if bool(value) != elem.is_selected():
                        elem.click()
                elif itype == "file":
                    elem.send_keys(str(value))
                else:
                    elem.clear()
                    for ch in str(value):
                        elem.send_keys(ch)
                        if self.config.humanize_actions:
                            time.sleep(random.uniform(0.01, 0.04))

            if submit_selector:
                submits = d.find_elements(By.CSS_SELECTOR, submit_selector)
                if submits:
                    submits[0].click()
                if wait_after_submit_ms > 0:
                    time.sleep(wait_after_submit_ms / 1000.0)

            elapsed = (time.perf_counter() - t0) * 1000.0
            return ActionResult(
                success=True,
                data={"fields": len(fields)},
                elapsed_ms=elapsed,
                url=d.current_url,
            )
        except Exception as e:
            elapsed = (time.perf_counter() - t0) * 1000.0
            return ActionResult(
                success=False, error=str(e), elapsed_ms=elapsed, url=d.current_url
            )

    async def form_filling(
        self,
        fields: Mapping[str, Any],
        submit_selector: Optional[str] = None,
        wait_after_submit_ms: int = 2000,
    ) -> ActionResult:
        return await asyncio.to_thread(
            self._sync_form_filling,
            fields,
            submit_selector,
            wait_after_submit_ms,
        )

    def _sync_execute_script(self, script: str, *args: Any) -> Any:
        d = self._ensure_active()
        return d.execute_script(script, *args)

    async def execute_script(self, script: str, *args: Any) -> Any:
        return await asyncio.to_thread(self._sync_execute_script, script, *args)

    async def get_content(self) -> str:
        d = self._ensure_active()
        return await asyncio.to_thread(lambda: d.page_source)

    async def get_page_source(self) -> str:
        return await self.get_content()

    def _sync_get_text(self, selector: str, default: str) -> str:
        d = self._ensure_active()
        try:
            elem = d.find_element(By.CSS_SELECTOR, selector)
            return elem.text.strip()
        except Exception:
            return default

    async def get_text(self, selector: str, default: str = "") -> str:
        return await asyncio.to_thread(self._sync_get_text, selector, default)

    def _sync_get_attribute(
        self, selector: str, attribute: str
    ) -> Optional[str]:
        d = self._ensure_active()
        try:
            elem = d.find_element(By.CSS_SELECTOR, selector)
            return elem.get_attribute(attribute)
        except Exception:
            return None

    async def get_attribute(
        self, selector: str, attribute: str
    ) -> Optional[str]:
        return await asyncio.to_thread(
            self._sync_get_attribute, selector, attribute
        )

    def _sync_click(self, selector: str) -> ActionResult:
        d = self._ensure_active()
        t0 = time.perf_counter()
        try:
            elem = WebDriverWait(
                d, self.config.timeout_ms / 1000.0
            ).until(
                EC.element_to_be_clickable((By.CSS_SELECTOR, selector))
            )
            elem.click()
            elapsed = (time.perf_counter() - t0) * 1000.0
            return ActionResult(
                success=True, elapsed_ms=elapsed, url=d.current_url
            )
        except Exception as e:
            elapsed = (time.perf_counter() - t0) * 1000.0
            return ActionResult(
                success=False, error=str(e), elapsed_ms=elapsed, url=d.current_url
            )

    async def click(
        self,
        selector: str,
        delay_ms: Optional[float] = None,
        timeout_ms: Optional[int] = None,
    ) -> ActionResult:
        return await asyncio.to_thread(self._sync_click, selector)

    def _sync_type_text(
        self, selector: str, text: str, clear_first: bool
    ) -> ActionResult:
        d = self._ensure_active()
        t0 = time.perf_counter()
        try:
            elem = WebDriverWait(
                d, self.config.timeout_ms / 1000.0
            ).until(
                EC.visibility_of_element_located((By.CSS_SELECTOR, selector))
            )
            if clear_first:
                elem.clear()
            for ch in text:
                elem.send_keys(ch)
                if self.config.humanize_actions:
                    time.sleep(random.uniform(0.015, 0.05))
            elapsed = (time.perf_counter() - t0) * 1000.0
            return ActionResult(
                success=True, elapsed_ms=elapsed, url=d.current_url
            )
        except Exception as e:
            elapsed = (time.perf_counter() - t0) * 1000.0
            return ActionResult(
                success=False, error=str(e), elapsed_ms=elapsed, url=d.current_url
            )

    async def type_text(
        self,
        selector: str,
        text: str,
        delay_ms: Optional[float] = None,
        clear_first: bool = True,
    ) -> ActionResult:
        return await asyncio.to_thread(
            self._sync_type_text, selector, text, clear_first
        )

    def _sync_press_key(self, key: str) -> ActionResult:
        d = self._ensure_active()
        t0 = time.perf_counter()
        try:
            key_mapped = getattr(Keys, key.upper(), key)
            from selenium.webdriver.common.action_chains import ActionChains

            ActionChains(d).send_keys(key_mapped).perform()
            elapsed = (time.perf_counter() - t0) * 1000.0
            return ActionResult(
                success=True, elapsed_ms=elapsed, url=d.current_url
            )
        except Exception as e:
            elapsed = (time.perf_counter() - t0) * 1000.0
            return ActionResult(
                success=False, error=str(e), elapsed_ms=elapsed, url=d.current_url
            )

    async def press_key(self, key: str) -> ActionResult:
        return await asyncio.to_thread(self._sync_press_key, key)

    def _sync_wait_for_selector(
        self, selector: str, state: str, timeout_ms: Optional[int]
    ) -> ActionResult:
        d = self._ensure_active()
        t0 = time.perf_counter()
        to = (timeout_ms or self.config.timeout_ms) / 1000.0
        try:
            if state in ("visible", "load"):
                cond = EC.visibility_of_element_located(
                    (By.CSS_SELECTOR, selector)
                )
            elif state in ("hidden", "detached"):
                cond = EC.invisibility_of_element_located(
                    (By.CSS_SELECTOR, selector)
                )
            else:
                cond = EC.presence_of_element_located(
                    (By.CSS_SELECTOR, selector)
                )
            WebDriverWait(d, to).until(cond)
            elapsed = (time.perf_counter() - t0) * 1000.0
            return ActionResult(
                success=True, elapsed_ms=elapsed, url=d.current_url
            )
        except Exception as e:
            elapsed = (time.perf_counter() - t0) * 1000.0
            return ActionResult(
                success=False, error=str(e), elapsed_ms=elapsed, url=d.current_url
            )

    async def wait_for_selector(
        self,
        selector: str,
        state: str = "visible",
        timeout_ms: Optional[int] = None,
    ) -> ActionResult:
        return await asyncio.to_thread(
            self._sync_wait_for_selector, selector, state, timeout_ms
        )

    def _sync_wait_for_url(
        self, url_pattern: Union[str, Pattern], timeout_ms: Optional[int]
    ) -> ActionResult:
        d = self._ensure_active()
        t0 = time.perf_counter()
        to = (timeout_ms or self.config.navigation_timeout_ms) / 1000.0
        try:
            if isinstance(url_pattern, re.Pattern):
                WebDriverWait(d, to).until(
                    lambda drv: bool(url_pattern.search(drv.current_url))
                )
            else:
                WebDriverWait(d, to).until(EC.url_contains(str(url_pattern)))
            elapsed = (time.perf_counter() - t0) * 1000.0
            return ActionResult(
                success=True, elapsed_ms=elapsed, url=d.current_url
            )
        except Exception as e:
            elapsed = (time.perf_counter() - t0) * 1000.0
            return ActionResult(
                success=False, error=str(e), elapsed_ms=elapsed, url=d.current_url
            )

    async def wait_for_url(
        self,
        url_pattern: Union[str, Pattern],
        timeout_ms: Optional[int] = None,
    ) -> ActionResult:
        return await asyncio.to_thread(
            self._sync_wait_for_url, url_pattern, timeout_ms
        )

    def _sync_wait_for_function(
        self, js_expr: str, timeout_ms: Optional[int]
    ) -> ActionResult:
        d = self._ensure_active()
        t0 = time.perf_counter()
        to = (timeout_ms or self.config.timeout_ms) / 1000.0
        try:
            WebDriverWait(d, to).until(
                lambda drv: bool(drv.execute_script(f"return ({js_expr});"))
            )
            elapsed = (time.perf_counter() - t0) * 1000.0
            return ActionResult(
                success=True, elapsed_ms=elapsed, url=d.current_url
            )
        except Exception as e:
            elapsed = (time.perf_counter() - t0) * 1000.0
            return ActionResult(
                success=False, error=str(e), elapsed_ms=elapsed, url=d.current_url
            )

    async def wait_for_function(
        self,
        js_expr: str,
        timeout_ms: Optional[int] = None,
        polling_ms: int = 100,
    ) -> ActionResult:
        return await asyncio.to_thread(
            self._sync_wait_for_function, js_expr, timeout_ms
        )

    async def wait_random(
        self, min_seconds: float = 0.5, max_seconds: float = 2.0
    ) -> None:
        await asyncio.sleep(random.uniform(min_seconds, max_seconds))

    def _sync_get_cookies(self) -> List[CookieItem]:
        d = self._ensure_active()
        raw = d.get_cookies()
        return [CookieItem.from_dict(c) for c in raw]

    async def get_cookies(self) -> List[CookieItem]:
        return await asyncio.to_thread(self._sync_get_cookies)

    def _sync_set_cookies(
        self, cookies: Sequence[Union[CookieItem, Dict[str, Any]]]
    ) -> None:
        d = self._ensure_active()
        for c in cookies:
            item = c if isinstance(c, CookieItem) else CookieItem.from_dict(c)
            payload: Dict[str, Any] = {"name": item.name, "value": item.value}
            if item.domain:
                payload["domain"] = item.domain
            if item.path:
                payload["path"] = item.path
            if item.expires:
                payload["expiry"] = int(item.expires)
            if item.secure:
                payload["secure"] = item.secure
            try:
                d.add_cookie(payload)
            except Exception as e:
                logger.debug(f"Failed to set individual cookie {item.name}: {e}")

    async def set_cookies(
        self, cookies: Sequence[Union[CookieItem, Dict[str, Any]]]
    ) -> None:
        await asyncio.to_thread(self._sync_set_cookies, cookies)

    def _sync_clear_cookies(self) -> None:
        d = self._ensure_active()
        d.delete_all_cookies()

    async def clear_cookies(self) -> None:
        await asyncio.to_thread(self._sync_clear_cookies)

    async def save_cookies(self, file_path: Union[str, Path]) -> Path:
        cookies = await self.get_cookies()
        p = Path(file_path)
        p.parent.mkdir(parents=True, exist_ok=True)
        data = [c.to_dict() for c in cookies]
        p.write_text(json.dumps(data, indent=2), encoding="utf-8")
        return p

    async def load_cookies(self, file_path: Union[str, Path]) -> List[CookieItem]:
        p = Path(file_path)
        if not p.exists():
            return []
        raw = json.loads(p.read_text(encoding="utf-8"))
        items = [CookieItem.from_dict(item) for item in raw]
        await self.set_cookies(items)
        return items

    async def get_current_url(self) -> str:
        d = self._ensure_active()
        return d.current_url

    async def get_title(self) -> str:
        d = self._ensure_active()
        return d.title


# ---------------------------------------------------------------------------
# Unified Browser Driver (Public Main Interface)
# ---------------------------------------------------------------------------


class UnifiedBrowserDriver:
    """Unified browser automation driver.

    Orchestrates Playwright (async primary) with automatic or explicit
    Selenium fallback, providing consistent actions across both frameworks.
    """

    def __init__(
        self,
        config: Optional[BrowserConfig] = None,
        **kwargs: Any,
    ) -> None:
        if config is not None:
            self.config = config
        else:
            self.config = BrowserConfig(**kwargs)

        self._backend: Optional[BaseDriverBackend] = None
        self._active_backend_type: Optional[BrowserBackend] = None

    @property
    def backend(self) -> BaseDriverBackend:
        """Return the active driver backend instance."""
        if not self._backend:
            raise RuntimeError(
                "Driver is not started. Use 'await driver.start()' or 'async with driver:'."
            )
        return self._backend

    @property
    def active_backend_type(self) -> Optional[BrowserBackend]:
        """Return which backend (PLAYWRIGHT or SELENIUM) is currently active."""
        return self._active_backend_type

    async def start(self) -> UnifiedBrowserDriver:
        """Start the driver, selecting Playwright or falling back to Selenium."""
        desired = self.config.backend

        if desired == BrowserBackend.PLAYWRIGHT:
            if not PLAYWRIGHT_AVAILABLE:
                raise ImportError(
                    "Playwright backend explicitly requested but playwright package is not installed."
                )
            self._backend = PlaywrightBackend(self.config)
            await self._backend.start()
            self._active_backend_type = BrowserBackend.PLAYWRIGHT
            return self

        if desired == BrowserBackend.SELENIUM:
            if not SELENIUM_AVAILABLE:
                raise ImportError(
                    "Selenium backend explicitly requested but selenium package is not installed."
                )
            self._backend = SeleniumBackend(self.config)
            await self._backend.start()
            self._active_backend_type = BrowserBackend.SELENIUM
            return self

        # AUTO mode: Try Playwright first, fall back to Selenium
        if PLAYWRIGHT_AVAILABLE:
            try:
                candidate = PlaywrightBackend(self.config)
                await candidate.start()
                self._backend = candidate
                self._active_backend_type = BrowserBackend.PLAYWRIGHT
                return self
            except Exception as exc:
                logger.warning(
                    f"Playwright initialization encountered an issue: {exc}. "
                    "Falling back to Selenium backend..."
                )

        if SELENIUM_AVAILABLE:
            candidate = SeleniumBackend(self.config)
            await candidate.start()
            self._backend = candidate
            self._active_backend_type = BrowserBackend.SELENIUM
            return self

        raise RuntimeError(
            "Neither Playwright nor Selenium could be initialized. Please install playwright or selenium."
        )

    async def stop(self) -> None:
        """Stop and clean up browser backend resources."""
        if self._backend:
            await self._backend.stop()
            self._backend = None
            self._active_backend_type = None

    async def __aenter__(self) -> UnifiedBrowserDriver:
        await self.start()
        return self

    async def __aexit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        await self.stop()

    # -----------------------------------------------------------------------
    # Delegated Actions
    # -----------------------------------------------------------------------

    async def navigate(
        self,
        url: str,
        wait_until: str = "load",
        timeout_ms: Optional[int] = None,
    ) -> ActionResult:
        """Navigate to a URL."""
        return await self.backend.navigate(url, wait_until, timeout_ms)

    async def search(
        self,
        query: str,
        search_engine_url: str = "https://duckduckgo.com",
        input_selector: Optional[str] = None,
        submit_selector: Optional[str] = None,
        wait_timeout_ms: Optional[int] = None,
    ) -> ActionResult:
        """Perform search query via search engine or current page search field."""
        return await self.backend.search(
            query,
            search_engine_url,
            input_selector,
            submit_selector,
            wait_timeout_ms,
        )

    async def login(
        self,
        url: str,
        username: str,
        password: str,
        username_selector: str = "input[type='text'], input[type='email'], input[name='username']",
        password_selector: str = "input[type='password'], input[name='password']",
        submit_selector: Optional[str] = "button[type='submit'], input[type='submit']",
        wait_for_selector: Optional[str] = None,
        cookies_file: Optional[Union[str, Path]] = None,
        timeout_ms: Optional[int] = None,
    ) -> ActionResult:
        """Perform login flow with optional persistent session cookie caching."""
        return await self.backend.login(
            url,
            username,
            password,
            username_selector,
            password_selector,
            submit_selector,
            wait_for_selector,
            cookies_file,
            timeout_ms,
        )

    async def screenshot(
        self,
        path: Optional[Union[str, Path]] = None,
        full_page: bool = False,
        selector: Optional[str] = None,
        quality: Optional[int] = None,
    ) -> bytes:
        """Capture viewport, full page, or element screenshot."""
        return await self.backend.screenshot(
            path, full_page, selector, quality
        )

    async def download_file(
        self,
        url_or_selector: str,
        destination_path: Union[str, Path],
        timeout_ms: Optional[int] = None,
    ) -> Path:
        """Download a file directly via URL or by clicking a download trigger."""
        return await self.backend.download_file(
            url_or_selector, destination_path, timeout_ms
        )

    async def form_filling(
        self,
        fields: Mapping[str, Any],
        submit_selector: Optional[str] = None,
        wait_after_submit_ms: int = 2000,
    ) -> ActionResult:
        """Fill multiple form inputs (text, select, radio, checkbox, file) and submit."""
        return await self.backend.form_filling(
            fields, submit_selector, wait_after_submit_ms
        )

    async def execute_script(self, script: str, *args: Any) -> Any:
        """Execute arbitrary JavaScript in page context and return result."""
        return await self.backend.execute_script(script, *args)

    async def get_content(self) -> str:
        """Retrieve the current HTML content of the page."""
        return await self.backend.get_content()

    async def get_page_source(self) -> str:
        """Alias for get_content."""
        return await self.backend.get_page_source()

    async def get_text(self, selector: str, default: str = "") -> str:
        """Extract inner text from element matching selector."""
        return await self.backend.get_text(selector, default)

    async def get_attribute(
        self, selector: str, attribute: str
    ) -> Optional[str]:
        """Extract attribute value from element matching selector."""
        return await self.backend.get_attribute(selector, attribute)

    async def click(
        self,
        selector: str,
        delay_ms: Optional[float] = None,
        timeout_ms: Optional[int] = None,
    ) -> ActionResult:
        """Click element matching selector."""
        return await self.backend.click(selector, delay_ms, timeout_ms)

    async def type_text(
        self,
        selector: str,
        text: str,
        delay_ms: Optional[float] = None,
        clear_first: bool = True,
    ) -> ActionResult:
        """Type text into element matching selector."""
        return await self.backend.type_text(
            selector, text, delay_ms, clear_first
        )

    async def press_key(self, key: str) -> ActionResult:
        """Press keyboard key (e.g. 'Enter', 'Tab', 'Escape')."""
        return await self.backend.press_key(key)

    async def wait_for_selector(
        self,
        selector: str,
        state: str = "visible",
        timeout_ms: Optional[int] = None,
    ) -> ActionResult:
        """Wait for element matching selector to achieve desired state."""
        return await self.backend.wait_for_selector(selector, state, timeout_ms)

    async def wait_for_url(
        self,
        url_pattern: Union[str, Pattern],
        timeout_ms: Optional[int] = None,
    ) -> ActionResult:
        """Wait for page URL to match pattern or substring."""
        return await self.backend.wait_for_url(url_pattern, timeout_ms)

    async def wait_for_function(
        self,
        js_expr: str,
        timeout_ms: Optional[int] = None,
        polling_ms: int = 100,
    ) -> ActionResult:
        """Wait until custom JavaScript expression evaluates to truthy."""
        return await self.backend.wait_for_function(
            js_expr, timeout_ms, polling_ms
        )

    async def wait_random(
        self, min_seconds: float = 0.5, max_seconds: float = 2.0
    ) -> None:
        """Pause execution for a random duration to mimic human pauses."""
        await self.backend.wait_random(min_seconds, max_seconds)

    async def get_cookies(self) -> List[CookieItem]:
        """Retrieve all active cookies in current browser session."""
        return await self.backend.get_cookies()

    async def set_cookies(
        self, cookies: Sequence[Union[CookieItem, Dict[str, Any]]]
    ) -> None:
        """Add cookies into current session context."""
        await self.backend.set_cookies(cookies)

    async def clear_cookies(self) -> None:
        """Remove all cookies from session context."""
        await self.backend.clear_cookies()

    async def save_cookies(self, file_path: Union[str, Path]) -> Path:
        """Export session cookies to a JSON file."""
        return await self.backend.save_cookies(file_path)

    async def load_cookies(self, file_path: Union[str, Path]) -> List[CookieItem]:
        """Load session cookies from a JSON file into current session."""
        return await self.backend.load_cookies(file_path)

    async def get_current_url(self) -> str:
        """Get the current page URL."""
        return await self.backend.get_current_url()

    async def get_title(self) -> str:
        """Get the current page title."""
        return await self.backend.get_title()


# Alias for concise usage
BrowserDriver = UnifiedBrowserDriver


# ---------------------------------------------------------------------------
# Synchronous Helper Wrapper
# ---------------------------------------------------------------------------


class SyncBrowserDriver:
    """Synchronous wrapper around UnifiedBrowserDriver for non-async environments."""

    def __init__(
        self,
        config: Optional[BrowserConfig] = None,
        **kwargs: Any,
    ) -> None:
        self._async_driver = UnifiedBrowserDriver(config=config, **kwargs)
        self._loop: Optional[asyncio.AbstractEventLoop] = None
        self._owns_loop = False

    def _get_or_create_loop(self) -> asyncio.AbstractEventLoop:
        try:
            return asyncio.get_running_loop()
        except RuntimeError:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            self._owns_loop = True
            return loop

    def _run(self, coro: Any) -> Any:
        loop = self._get_or_create_loop()
        if loop.is_running():
            # In an already running loop in thread, run in executor
            import concurrent.futures

            with concurrent.futures.ThreadPoolExecutor(max_workers=1) as ex:
                return ex.submit(asyncio.run, coro).result()
        return loop.run_until_complete(coro)

    def start(self) -> SyncBrowserDriver:
        self._run(self._async_driver.start())
        return self

    def stop(self) -> None:
        self._run(self._async_driver.stop())
        if self._owns_loop and self._loop and not self._loop.is_closed():
            self._loop.close()

    def __enter__(self) -> SyncBrowserDriver:
        return self.start()

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        self.stop()

    def navigate(
        self,
        url: str,
        wait_until: str = "load",
        timeout_ms: Optional[int] = None,
    ) -> ActionResult:
        return self._run(
            self._async_driver.navigate(url, wait_until, timeout_ms)
        )

    def search(
        self,
        query: str,
        search_engine_url: str = "https://duckduckgo.com",
        input_selector: Optional[str] = None,
        submit_selector: Optional[str] = None,
        wait_timeout_ms: Optional[int] = None,
    ) -> ActionResult:
        return self._run(
            self._async_driver.search(
                query,
                search_engine_url,
                input_selector,
                submit_selector,
                wait_timeout_ms,
            )
        )

    def login(
        self,
        url: str,
        username: str,
        password: str,
        username_selector: str = "input[type='text'], input[type='email'], input[name='username']",
        password_selector: str = "input[type='password'], input[name='password']",
        submit_selector: Optional[str] = "button[type='submit'], input[type='submit']",
        wait_for_selector: Optional[str] = None,
        cookies_file: Optional[Union[str, Path]] = None,
        timeout_ms: Optional[int] = None,
    ) -> ActionResult:
        return self._run(
            self._async_driver.login(
                url,
                username,
                password,
                username_selector,
                password_selector,
                submit_selector,
                wait_for_selector,
                cookies_file,
                timeout_ms,
            )
        )

    def screenshot(
        self,
        path: Optional[Union[str, Path]] = None,
        full_page: bool = False,
        selector: Optional[str] = None,
        quality: Optional[int] = None,
    ) -> bytes:
        return self._run(
            self._async_driver.screenshot(path, full_page, selector, quality)
        )

    def download_file(
        self,
        url_or_selector: str,
        destination_path: Union[str, Path],
        timeout_ms: Optional[int] = None,
    ) -> Path:
        return self._run(
            self._async_driver.download_file(
                url_or_selector, destination_path, timeout_ms
            )
        )

    def form_filling(
        self,
        fields: Mapping[str, Any],
        submit_selector: Optional[str] = None,
        wait_after_submit_ms: int = 2000,
    ) -> ActionResult:
        return self._run(
            self._async_driver.form_filling(
                fields, submit_selector, wait_after_submit_ms
            )
        )

    def execute_script(self, script: str, *args: Any) -> Any:
        return self._run(self._async_driver.execute_script(script, *args))

    def get_content(self) -> str:
        return self._run(self._async_driver.get_content())

    def get_text(self, selector: str, default: str = "") -> str:
        return self._run(self._async_driver.get_text(selector, default))

    def get_attribute(self, selector: str, attribute: str) -> Optional[str]:
        return self._run(self._async_driver.get_attribute(selector, attribute))

    def click(
        self,
        selector: str,
        delay_ms: Optional[float] = None,
        timeout_ms: Optional[int] = None,
    ) -> ActionResult:
        return self._run(self._async_driver.click(selector, delay_ms, timeout_ms))

    def type_text(
        self,
        selector: str,
        text: str,
        delay_ms: Optional[float] = None,
        clear_first: bool = True,
    ) -> ActionResult:
        return self._run(
            self._async_driver.type_text(
                selector, text, delay_ms, clear_first
            )
        )

    def wait_for_selector(
        self,
        selector: str,
        state: str = "visible",
        timeout_ms: Optional[int] = None,
    ) -> ActionResult:
        return self._run(
            self._async_driver.wait_for_selector(selector, state, timeout_ms)
        )

    def wait_for_url(
        self,
        url_pattern: Union[str, Pattern],
        timeout_ms: Optional[int] = None,
    ) -> ActionResult:
        return self._run(
            self._async_driver.wait_for_url(url_pattern, timeout_ms)
        )

    def wait_random(
        self, min_seconds: float = 0.5, max_seconds: float = 2.0
    ) -> None:
        self._run(self._async_driver.wait_random(min_seconds, max_seconds))

    def get_cookies(self) -> List[CookieItem]:
        return self._run(self._async_driver.get_cookies())

    def set_cookies(
        self, cookies: Sequence[Union[CookieItem, Dict[str, Any]]]
    ) -> None:
        self._run(self._async_driver.set_cookies(cookies))

    def clear_cookies(self) -> None:
        self._run(self._async_driver.clear_cookies())

    def save_cookies(self, file_path: Union[str, Path]) -> Path:
        return self._run(self._async_driver.save_cookies(file_path))

    def load_cookies(self, file_path: Union[str, Path]) -> List[CookieItem]:
        return self._run(self._async_driver.load_cookies(file_path))

    def get_current_url(self) -> str:
        return self._run(self._async_driver.get_current_url())

    def get_title(self) -> str:
        return self._run(self._async_driver.get_title())
