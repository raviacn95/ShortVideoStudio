"""API Endpoints package."""

from ai_platform.api.endpoints.chat import router as chat_router
from ai_platform.api.endpoints.video import router as video_router
from ai_platform.api.endpoints.search import router as search_router

__all__ = [
    "chat_router",
    "video_router",
    "search_router",
]
