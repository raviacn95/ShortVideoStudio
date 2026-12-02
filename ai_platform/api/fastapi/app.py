"""FastAPI Application Factory for ShortVideoStudio AI Platform.

Features:
- Application factory: `create_app()`
- Comprehensive lifespan event management (startup initialization, directory verification, graceful shutdown)
- Configurable CORS middleware with environment overrides
- Request ID correlation (`X-Request-ID`) and performance timing (`X-Process-Time`)
- Unified global error handling (HTTPException, RequestValidationError, unhandled exceptions)
- Health check endpoints (/health, /ready, /live, /api/health) with subsystem diagnostics
- Custom OpenAPI schema definition with Bearer and API Key security schemes
- Modular endpoint routing mounting /api/chat, /api/video, and /api/search
"""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from datetime import datetime, timezone
import logging
import os
from pathlib import Path
import sys
import time
import traceback
from typing import Any, AsyncGenerator, Callable, Dict, List, Optional
import uuid

from fastapi import FastAPI, HTTPException, Request, Response, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.openapi.utils import get_openapi
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint

# Local module imports
from ai_platform.api.auth.middleware import RateLimitMiddleware
from ai_platform.api.endpoints.chat import router as chat_router
from ai_platform.api.endpoints.search import router as search_router
from ai_platform.api.endpoints.video import router as video_router

# Optional settings and logger imports
try:
    from ai_platform.common.config.settings import get_settings
    _settings = get_settings()
except Exception:
    _settings = None  # type: ignore

try:
    from ai_platform.llm.router import llm
    _llm_available = True
except Exception:
    _llm_available = False

logger = logging.getLogger("ai_platform.api.fastapi.app")

# Application Start Timestamp for uptime calculation
_app_start_time = time.time()


# -----------------------------------------------------------------------------
# Health Check Models
# -----------------------------------------------------------------------------

class SubsystemStatus(BaseModel):
    """Health status of an individual platform component."""
    status: str = Field(description="'healthy', 'degraded', or 'unhealthy'")
    details: Dict[str, Any] = Field(default_factory=dict)


class HealthResponse(BaseModel):
    """Comprehensive health check diagnostics."""
    status: str = Field(default="ok", description="'ok' or 'degraded'")
    app_name: str
    version: str
    environment: str
    uptime_seconds: float
    timestamp: str
    subsystems: Dict[str, SubsystemStatus] = Field(default_factory=dict)


# -----------------------------------------------------------------------------
# Lifespan Management
# -----------------------------------------------------------------------------

@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """
    Manage lifecycle events for the application.
    Executes startup checks and shutdown cleanup.
    """
    global _app_start_time
    _app_start_time = time.time()

    logger.info("Starting ShortVideoStudio AI Platform API...")

    # 1. Ensure required storage directories exist
    base_dirs = ["output", "output/videos", "temp", "data", ".cache/store"]
    for d in base_dirs:
        try:
            p = Path(d)
            p.mkdir(parents=True, exist_ok=True)
        except Exception as exc:
            logger.warning("Could not create directory '%s': %s", d, exc)

    if _settings and hasattr(_settings, "storage"):
        try:
            _settings.storage.ensure_directories()
        except Exception as exc:
            logger.warning("Failed ensuring settings storage directories: %s", exc)

    # 2. Check LLM providers
    if _llm_available:
        try:
            available = llm.get_available_providers()
            logger.info("Active LLM providers detected: %s", available if available else "None (Mock mode active)")
        except Exception as exc:
            logger.warning("Error detecting LLM providers on startup: %s", exc)

    logger.info("AI Platform API startup sequence complete. Ready to receive requests.")

    yield  # Application serves requests

    # 3. Graceful shutdown sequence
    logger.info("Initiating AI Platform API shutdown sequence...")
    # Clean up any transient background resources
    logger.info("Shutdown complete. Goodbye.")


# -----------------------------------------------------------------------------
# Custom Middleware: Request ID & Timing
# -----------------------------------------------------------------------------

class RequestTimingAndCorrelationMiddleware(BaseHTTPMiddleware):
    """
    Attaches a unique X-Request-ID correlation header and measures
    execution latency in X-Process-Time header.
    """
    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        start_time = time.perf_counter()

        # Retrieve or generate correlation ID
        request_id = request.headers.get("X-Request-ID") or f"req-{uuid.uuid4().hex[:12]}"
        request.state.request_id = request_id

        response = await call_next(request)

        # Compute elapsed time
        elapsed_seconds = time.perf_counter() - start_time
        response.headers["X-Request-ID"] = request_id
        response.headers["X-Process-Time"] = f"{elapsed_seconds:.4f}"

        return response


# -----------------------------------------------------------------------------
# Global Error Handlers
# -----------------------------------------------------------------------------

def register_exception_handlers(app: FastAPI) -> None:
    """Register uniform JSON error handlers for all exceptions."""

    @app.exception_handler(HTTPException)
    async def http_exception_handler(request: Request, exc: HTTPException) -> JSONResponse:
        request_id = getattr(request.state, "request_id", None)
        logger.warning(
            "HTTP %d error on %s %s: %s [request_id=%s]",
            exc.status_code,
            request.method,
            request.url.path,
            exc.detail,
            request_id,
        )
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error": {
                    "code": exc.status_code,
                    "type": "HTTPException",
                    "message": exc.detail,
                    "request_id": request_id,
                }
            },
            headers=getattr(exc, "headers", None) or {},
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
        request_id = getattr(request.state, "request_id", None)
        logger.warning("Validation error on %s %s: %s [request_id=%s]", request.method, request.url.path, exc.errors(), request_id)
        
        # Format validation error details cleanly
        formatted_errors = []
        for err in exc.errors():
            loc = " -> ".join([str(x) for x in err.get("loc", [])])
            formatted_errors.append({
                "location": loc,
                "message": err.get("msg", "Invalid value"),
                "type": err.get("type", "value_error"),
            })

        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content={
                "error": {
                    "code": 422,
                    "type": "ValidationError",
                    "message": "Input validation failed. Please review the supplied parameters.",
                    "details": formatted_errors,
                    "request_id": request_id,
                }
            },
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        request_id = getattr(request.state, "request_id", None)
        logger.error(
            "Unhandled server exception on %s %s: %s [request_id=%s]",
            request.method,
            request.url.path,
            exc,
            request_id,
            exc_info=True,
        )
        debug_mode = os.getenv("DEBUG", "false").lower() in ("true", "1", "yes")

        error_payload: Dict[str, Any] = {
            "code": 500,
            "type": type(exc).__name__,
            "message": "An internal server error occurred. Please contact platform support.",
            "request_id": request_id,
        }

        if debug_mode:
            error_payload["debug_message"] = str(exc)
            error_payload["traceback"] = traceback.format_exc().splitlines()

        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"error": error_payload},
        )


# -----------------------------------------------------------------------------
# OpenAPI Customizer
# -----------------------------------------------------------------------------

def custom_openapi(app: FastAPI) -> Dict[str, Any]:
    """Generate OpenAPI schema including Bearer Token and API Key security schemes."""
    if app.openapi_schema:
        return app.openapi_schema

    openapi_schema = get_openapi(
        title=app.title,
        version=app.version,
        description=app.description,
        routes=app.routes,
    )

    # Ensure components and security schemes are declared
    if "components" not in openapi_schema:
        openapi_schema["components"] = {}

    openapi_schema["components"]["securitySchemes"] = {
        "ApiKeyAuth": {
            "type": "apiKey",
            "in": "header",
            "name": "X-API-Key",
            "description": "Standard API Key sent via X-API-Key header",
        },
        "BearerAuth": {
            "type": "http",
            "scheme": "bearer",
            "bearerFormat": "JWT",
            "description": "OAuth2 / JWT Bearer access token",
        },
    }

    # Add security requirement globally
    openapi_schema["security"] = [
        {"ApiKeyAuth": []},
        {"BearerAuth": []},
    ]

    # Tags metadata for documentation grouping
    openapi_schema["tags"] = [
        {"name": "System", "description": "Liveness, readiness, and subsystem diagnostics"},
        {"name": "Chat", "description": "LLM conversations and token streaming via Server-Sent Events (SSE)"},
        {"name": "Video", "description": "Asynchronous short-form video generation and render queue management"},
        {"name": "Search / RAG", "description": "Semantic document indexing, vector retrieval, and question answering"},
    ]

    app.openapi_schema = openapi_schema
    return app.openapi_schema


# -----------------------------------------------------------------------------
# Health Check Route Registration
# -----------------------------------------------------------------------------

def register_health_routes(app: FastAPI) -> None:
    """Register comprehensive health, readiness, and liveness endpoints."""

    @app.get("/health", response_model=HealthResponse, tags=["System"], summary="Platform Health Check")
    @app.get("/api/health", response_model=HealthResponse, tags=["System"], include_in_schema=False)
    async def health_check() -> HealthResponse:
        uptime = time.time() - _app_start_time
        now_iso = datetime.now(timezone.utc).isoformat()

        # Check storage subsystem
        output_dir = Path("output")
        storage_healthy = output_dir.exists() and os.access(str(output_dir), os.W_OK)
        storage_subsystem = SubsystemStatus(
            status="healthy" if storage_healthy else "degraded",
            details={"output_writable": storage_healthy, "path": str(output_dir.resolve())},
        )

        # Check LLM subsystem
        llm_subsystem = SubsystemStatus(
            status="healthy",
            details={
                "available_providers": llm.get_available_providers() if _llm_available else [],
                "mock_fallback_enabled": True,
            },
        )

        subsystems = {
            "storage": storage_subsystem,
            "llm": llm_subsystem,
        }

        overall_status = "ok" if storage_healthy else "degraded"

        return HealthResponse(
            status=overall_status,
            app_name=app.title,
            version=app.version,
            environment=os.getenv("ENVIRONMENT", "development"),
            uptime_seconds=round(uptime, 2),
            timestamp=now_iso,
            subsystems=subsystems,
        )

    @app.get("/ready", tags=["System"], summary="Kubernetes Readiness Probe")
    async def readiness_probe() -> Dict[str, str]:
        return {"status": "ready"}

    @app.get("/live", tags=["System"], summary="Kubernetes Liveness Probe")
    async def liveness_probe() -> Dict[str, str]:
        return {"status": "live"}


# -----------------------------------------------------------------------------
# Application Factory
# -----------------------------------------------------------------------------

def create_app(
    title: str = "ShortVideoStudio AI Platform",
    version: str = "1.0.0",
    description: Optional[str] = None,
    docs_url: Optional[str] = "/docs",
    redoc_url: Optional[str] = "/redoc",
    openapi_url: Optional[str] = "/openapi.json",
    enable_rate_limiting: bool = True,
    cors_origins: Optional[List[str]] = None,
) -> FastAPI:
    """
    Instantiate and configure the complete FastAPI application instance.
    """
    app_description = description or (
        "High-performance AI backend for ShortVideoStudio: "
        "Unified LLM Chat with SSE, Asynchronous Video Rendering Pipeline, "
        "and Semantic Search / RAG Engine."
    )

    # 1. Initialize FastAPI instance
    app = FastAPI(
        title=title,
        version=version,
        description=app_description,
        docs_url=docs_url,
        redoc_url=redoc_url,
        openapi_url=openapi_url,
        lifespan=lifespan,
    )

    # 2. Configure CORS Middleware
    if cors_origins is None:
        raw_origins = os.getenv("ALLOWED_ORIGINS", "*")
        cors_origins = [o.strip() for o in raw_origins.split(",") if o.strip()]

    app.add_middleware(
        CORSMiddleware,
        allow_origins=cors_origins if cors_origins else ["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        max_age=86400,
    )

    # 3. Add Request Timing & Correlation ID Middleware
    app.add_middleware(RequestTimingAndCorrelationMiddleware)

    # 4. Add Rate Limiting Middleware
    if enable_rate_limiting and os.getenv("DISABLE_RATE_LIMIT", "false").lower() not in ("true", "1", "yes"):
        app.add_middleware(RateLimitMiddleware)

    # 5. Register Global Exception Handlers
    register_exception_handlers(app)

    # 6. Register Health Check Endpoints
    register_health_routes(app)

    # 7. Mount Routers under /api
    # Chat Router: /api/chat
    app.include_router(chat_router, prefix="/api")
    # Video Router: /api/video
    app.include_router(video_router, prefix="/api")
    # Search / RAG Router: /api/search
    app.include_router(search_router, prefix="/api")

    # 8. Attach Custom OpenAPI Schema Builder
    app.openapi = lambda: custom_openapi(app)  # type: ignore

    return app


# -----------------------------------------------------------------------------
# Default Singleton Application Instance
# -----------------------------------------------------------------------------

app: FastAPI = create_app()

__all__ = [
    "create_app",
    "app",
    "lifespan",
    "HealthResponse",
    "SubsystemStatus",
]
