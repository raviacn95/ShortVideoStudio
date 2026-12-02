"""FastAPI package for AI Platform."""

from ai_platform.api.fastapi.app import (
    HealthResponse,
    SubsystemStatus,
    app,
    create_app,
    lifespan,
)

__all__ = [
    "create_app",
    "app",
    "lifespan",
    "HealthResponse",
    "SubsystemStatus",
]
