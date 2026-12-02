"""Authentication, authorization, and rate limiting middleware for AI Platform API.

Provides:
- API Key authentication (via X-API-Key header or api_key query param)
- Bearer token / JWT authentication and verification
- Configurable sliding-window rate limiting ASGI middleware & route dependencies
- Role and scope-based authorization helpers
- Development bypass and guest user fallbacks
"""

from __future__ import annotations

import asyncio
from collections import defaultdict
from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import json
import logging
import os
import secrets
import time
from typing import Any, Callable, Dict, List, Optional, Set, Tuple, Union

from fastapi import Depends, HTTPException, Request, Response, Security, status
from fastapi.security import (
    APIKeyHeader,
    APIKeyQuery,
    HTTPAuthorizationCredentials,
    HTTPBearer,
    SecurityScopes,
)
from pydantic import BaseModel, Field
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.responses import JSONResponse

# Optional PyJWT import with graceful fallback
try:
    import jwt
    from jwt.exceptions import ExpiredSignatureError, InvalidTokenError, PyJWTError
    JWT_AVAILABLE = True
except ImportError:
    jwt = None  # type: ignore
    JWT_AVAILABLE = False

    class PyJWTError(Exception):  # type: ignore
        pass

    class ExpiredSignatureError(PyJWTError):  # type: ignore
        pass

    class InvalidTokenError(PyJWTError):  # type: ignore
        pass

# Optional Settings import
try:
    from ai_platform.common.config.settings import get_settings
    _settings_available = True
except ImportError:
    _settings_available = False

logger = logging.getLogger("ai_platform.api.auth")

# -----------------------------------------------------------------------------
# Configuration Constants & Models
# -----------------------------------------------------------------------------

DEFAULT_SECRET_KEY = os.getenv("JWT_SECRET_KEY", "shortvideostudio-default-insecure-secret-key-change-me")
DEFAULT_ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")
DEFAULT_ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "1440"))  # 24 hours
DEFAULT_RATE_LIMIT_REQUESTS = int(os.getenv("RATE_LIMIT_REQUESTS", "100"))
DEFAULT_RATE_LIMIT_WINDOW_SECONDS = int(os.getenv("RATE_LIMIT_WINDOW_SECONDS", "60"))
API_KEY_HEADER_NAME = "X-API-Key"
API_KEY_QUERY_NAME = "api_key"


class AuthenticatedUser(BaseModel):
    """Represents an authenticated client or user identity in the system."""
    user_id: str = Field(description="Unique identifier for user or client service")
    username: Optional[str] = Field(default=None, description="Human-readable name or identity")
    roles: List[str] = Field(default_factory=lambda: ["user"], description="Assigned authorization roles")
    scopes: List[str] = Field(default_factory=list, description="Permitted OAuth/API scopes")
    auth_method: str = Field(default="api_key", description="'api_key', 'bearer', or 'anonymous'")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Additional context or claims")

    @property
    def is_admin(self) -> bool:
        return "admin" in self.roles or "superuser" in self.roles

    def has_scope(self, scope: str) -> bool:
        return self.is_admin or (scope in self.scopes) or ("*" in self.scopes)


class TokenPayload(BaseModel):
    """Decoded JWT Token payload structure."""
    sub: str = Field(description="Subject identifier (user_id)")
    exp: int = Field(description="Expiration timestamp")
    iat: int = Field(description="Issued at timestamp")
    roles: List[str] = Field(default_factory=lambda: ["user"])
    scopes: List[str] = Field(default_factory=list)
    username: Optional[str] = None
    client_id: Optional[str] = None


class RateLimitStatus(BaseModel):
    """Rate limit status details for headers and introspection."""
    limit: int
    remaining: int
    reset_epoch: int
    retry_after: int = 0
    is_exceeded: bool = False


# -----------------------------------------------------------------------------
# Key Registry & Validation
# -----------------------------------------------------------------------------

def _get_configured_api_keys() -> Set[str]:
    """Retrieve allowed API keys from environment or Settings singleton."""
    keys: Set[str] = set()

    # 1. Direct environment variable
    raw_env_keys = os.getenv("API_KEYS", "") or os.getenv("APP_API_KEYS", "")
    if raw_env_keys:
        for k in raw_env_keys.split(","):
            cleaned = k.strip()
            if cleaned:
                keys.add(cleaned)

    single_key = os.getenv("API_KEY") or os.getenv("ADMIN_API_KEY")
    if single_key:
        keys.add(single_key.strip())

    # 2. Check settings instance if available
    if _settings_available:
        try:
            s = get_settings()
            # If storage or API settings configured custom internal platform keys
            custom_key = s.api.get_key("platform") or s.api.get_key("admin")
            if custom_key:
                keys.add(custom_key.strip())
        except Exception:
            pass

    return keys


# -----------------------------------------------------------------------------
# JWT Generation & Decoding Utilities
# -----------------------------------------------------------------------------

def create_access_token(
    data: Dict[str, Any],
    expires_delta: Optional[timedelta] = None,
    secret_key: str = DEFAULT_SECRET_KEY,
    algorithm: str = DEFAULT_ALGORITHM,
) -> str:
    """Generate a signed JWT bearer access token."""
    to_encode = data.copy()
    now = datetime.now(timezone.utc)
    if expires_delta:
        expire = now + expires_delta
    else:
        expire = now + timedelta(minutes=DEFAULT_ACCESS_TOKEN_EXPIRE_MINUTES)

    to_encode.update({
        "exp": int(expire.timestamp()),
        "iat": int(now.timestamp()),
    })

    if JWT_AVAILABLE:
        return jwt.encode(to_encode, secret_key, algorithm=algorithm)
    else:
        # Fallback signature using HMAC-SHA256 if PyJWT is missing
        header = {"alg": "HS256", "typ": "JWT"}
        import base64
        h_b64 = base64.urlsafe_b64encode(json.dumps(header).encode()).rstrip(b"=").decode()
        p_b64 = base64.urlsafe_b64encode(json.dumps(to_encode).encode()).rstrip(b"=").decode()
        signing_input = f"{h_b64}.{p_b64}".encode()
        signature = hmac.new(secret_key.encode(), signing_input, hashlib.sha256).digest()
        s_b64 = base64.urlsafe_b64encode(signature).rstrip(b"=").decode()
        return f"{h_b64}.{p_b64}.{s_b64}"


def decode_access_token(
    token: str,
    secret_key: str = DEFAULT_SECRET_KEY,
    algorithms: Optional[List[str]] = None,
) -> TokenPayload:
    """Verify and decode a signed JWT bearer access token."""
    if algorithms is None:
        algorithms = [DEFAULT_ALGORITHM]

    if JWT_AVAILABLE:
        try:
            payload = jwt.decode(token, secret_key, algorithms=algorithms)
            return TokenPayload(
                sub=payload.get("sub", "unknown"),
                exp=payload.get("exp", 0),
                iat=payload.get("iat", 0),
                roles=payload.get("roles", ["user"]),
                scopes=payload.get("scopes", []),
                username=payload.get("username"),
                client_id=payload.get("client_id"),
            )
        except ExpiredSignatureError:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Bearer token has expired",
                headers={"WWW-Authenticate": "Bearer error=\"invalid_token\", error_description=\"The token expired\""},
            )
        except (InvalidTokenError, PyJWTError) as exc:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail=f"Invalid bearer token: {str(exc)}",
                headers={"WWW-Authenticate": "Bearer error=\"invalid_token\""},
            )
    else:
        # Fallback decoder for HMAC-SHA256
        import base64
        parts = token.split(".")
        if len(parts) != 3:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Malformed bearer token format",
            )
        h_b64, p_b64, s_b64 = parts
        signing_input = f"{h_b64}.{p_b64}".encode()
        expected_sig = hmac.new(secret_key.encode(), signing_input, hashlib.sha256).digest()
        expected_b64 = base64.urlsafe_b64encode(expected_sig).rstrip(b"=").decode()
        if not hmac.compare_digest(s_b64, expected_b64):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid bearer token signature",
            )
        # Pad payload if necessary
        rem = len(p_b64) % 4
        padded = p_b64 + ("=" * (4 - rem) if rem else "")
        payload = json.loads(base64.urlsafe_b64decode(padded.encode()).decode())
        exp = payload.get("exp", 0)
        if exp and exp < time.time():
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Bearer token has expired",
            )
        return TokenPayload(
            sub=payload.get("sub", "unknown"),
            exp=exp,
            iat=payload.get("iat", 0),
            roles=payload.get("roles", ["user"]),
            scopes=payload.get("scopes", []),
            username=payload.get("username"),
            client_id=payload.get("client_id"),
        )


# -----------------------------------------------------------------------------
# Security Schemes
# -----------------------------------------------------------------------------

api_key_header_scheme = APIKeyHeader(name=API_KEY_HEADER_NAME, auto_error=False)
api_key_query_scheme = APIKeyQuery(name=API_KEY_QUERY_NAME, auto_error=False)
bearer_scheme = HTTPBearer(auto_error=False)


# -----------------------------------------------------------------------------
# Authentication Dependencies
# -----------------------------------------------------------------------------

async def get_api_key(
    header_key: Optional[str] = Security(api_key_header_scheme),
    query_key: Optional[str] = Security(api_key_query_scheme),
) -> Optional[str]:
    """Extract API key from header or query parameter."""
    return header_key or query_key


async def authenticate_api_key(
    api_key: Optional[str] = Depends(get_api_key),
) -> Optional[AuthenticatedUser]:
    """Validate API key against configured valid keys."""
    if not api_key:
        return None

    valid_keys = _get_configured_api_keys()

    # If no keys configured on server, allow all or generate admin for development
    if not valid_keys:
        return AuthenticatedUser(
            user_id="dev-client",
            username="Development Client",
            roles=["admin", "user"],
            scopes=["*"],
            auth_method="api_key",
            metadata={"key_prefix": api_key[:4] if len(api_key) >= 4 else "***"},
        )

    # Constant time comparison
    is_valid = any(secrets.compare_digest(api_key, vk) for vk in valid_keys)
    if is_valid:
        is_admin = api_key.startswith("admin_") or api_key == os.getenv("ADMIN_API_KEY")
        return AuthenticatedUser(
            user_id=f"client_{hashlib.sha256(api_key.encode()).hexdigest()[:12]}",
            username="Authorized API Client",
            roles=["admin", "user"] if is_admin else ["user"],
            scopes=["*"] if is_admin else ["read", "write"],
            auth_method="api_key",
            metadata={"key_prefix": api_key[:4]},
        )

    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or unrecognized API Key",
        headers={"WWW-Authenticate": f"ApiKey {API_KEY_HEADER_NAME}"},
    )


async def authenticate_bearer_token(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
) -> Optional[AuthenticatedUser]:
    """Validate Bearer JWT Token."""
    if not credentials or credentials.scheme.lower() != "bearer":
        return None

    token = credentials.credentials
    payload = decode_access_token(token)

    return AuthenticatedUser(
        user_id=payload.sub,
        username=payload.username or payload.sub,
        roles=payload.roles,
        scopes=payload.scopes,
        auth_method="bearer",
        metadata={"client_id": payload.client_id, "iat": payload.iat},
    )


async def get_current_user(
    api_user: Optional[AuthenticatedUser] = Depends(authenticate_api_key),
    bearer_user: Optional[AuthenticatedUser] = Depends(authenticate_bearer_token),
) -> Optional[AuthenticatedUser]:
    """
    Combined dependency returning the authenticated user from Bearer or API Key.
    Returns None if neither was supplied.
    """
    return bearer_user or api_user


def require_auth(
    required_roles: Optional[List[str]] = None,
    required_scopes: Optional[List[str]] = None,
) -> Callable[..., AuthenticatedUser]:
    """
    Factory creating an endpoint dependency that enforces authentication,
    and optionally validates required roles and scopes.
    """
    async def _dependency(
        user: Optional[AuthenticatedUser] = Depends(get_current_user),
    ) -> AuthenticatedUser:
        # Development mode bypass if auth is entirely disabled via env
        auth_disabled = os.getenv("DISABLE_AUTH", "false").lower() in ("true", "1", "yes")
        if not user and auth_disabled:
            return AuthenticatedUser(
                user_id="anonymous-dev",
                username="Anonymous Developer",
                roles=["admin", "user"],
                scopes=["*"],
                auth_method="anonymous",
            )

        # In development if no keys are configured, provide guest access
        valid_keys = _get_configured_api_keys()
        if not user and not valid_keys and os.getenv("ENVIRONMENT", "development") == "development":
            return AuthenticatedUser(
                user_id="local-dev-user",
                username="Local Developer",
                roles=["admin", "user"],
                scopes=["*"],
                auth_method="anonymous",
            )

        if not user:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Authentication required. Please provide a valid Bearer token or X-API-Key header.",
                headers={"WWW-Authenticate": "Bearer, ApiKey"},
            )

        # Check roles
        if required_roles and not user.is_admin:
            if not any(role in user.roles for role in required_roles):
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail=f"Access denied: Missing required role(s): {', '.join(required_roles)}",
                )

        # Check scopes
        if required_scopes and not user.is_admin:
            if not all(user.has_scope(scope) for scope in required_scopes):
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail=f"Access denied: Missing required scope(s): {', '.join(required_scopes)}",
                )

        return user

    return _dependency


# Standard dependency shortcuts
require_authenticated_user = require_auth()
require_admin = require_auth(required_roles=["admin"])


# -----------------------------------------------------------------------------
# Rate Limiting Subsystem
# -----------------------------------------------------------------------------

class InMemoryRateLimiter:
    """
    Sliding window in-memory rate limiter with per-client tracking and cleanup.
    Thread-safe and async-safe.
    """
    def __init__(self, requests_limit: int = 100, window_seconds: int = 60):
        self.requests_limit = requests_limit
        self.window_seconds = window_seconds
        self._history: Dict[str, List[float]] = defaultdict(list)
        self._lock = asyncio.Lock()
        self._last_cleanup = time.time()

    async def check(self, client_key: str, cost: int = 1) -> RateLimitStatus:
        """
        Check and record an access attempt for the specified client key.
        Returns RateLimitStatus.
        """
        async with self._lock:
            now = time.time()
            cutoff = now - self.window_seconds

            # Periodic cleanup of expired clients every 5 minutes
            if now - self._last_cleanup > 300:
                self._cleanup_stale(cutoff)
                self._last_cleanup = now

            timestamps = self._history[client_key]
            # Filter out entries older than window
            self._history[client_key] = [t for t in timestamps if t > cutoff]
            timestamps = self._history[client_key]

            current_count = len(timestamps)
            limit = self.requests_limit
            remaining = max(0, limit - current_count)
            reset_epoch = int(timestamps[0] + self.window_seconds) if timestamps else int(now + self.window_seconds)
            retry_after = max(1, reset_epoch - int(now))

            if current_count + cost > limit:
                return RateLimitStatus(
                    limit=limit,
                    remaining=0,
                    reset_epoch=reset_epoch,
                    retry_after=retry_after,
                    is_exceeded=True,
                )

            # Record this request
            for _ in range(cost):
                self._history[client_key].append(now)

            return RateLimitStatus(
                limit=limit,
                remaining=max(0, limit - (current_count + cost)),
                reset_epoch=reset_epoch,
                retry_after=0,
                is_exceeded=False,
            )

    def _cleanup_stale(self, cutoff: float) -> None:
        """Remove empty entries from memory."""
        stale = [k for k, v in self._history.items() if not v or v[-1] <= cutoff]
        for k in stale:
            del self._history[k]

    def reset(self) -> None:
        """Clear all rate limit histories."""
        self._history.clear()


# Global default rate limiter instance
global_rate_limiter = InMemoryRateLimiter(
    requests_limit=DEFAULT_RATE_LIMIT_REQUESTS,
    window_seconds=DEFAULT_RATE_LIMIT_WINDOW_SECONDS,
)


def get_client_identifier(request: Request, user: Optional[AuthenticatedUser] = None) -> str:
    """Derive unique client identifier for rate limiting from user or IP."""
    if user and user.user_id:
        return f"user:{user.user_id}"

    # Check forward headers for reverse proxies
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        client_ip = forwarded.split(",")[0].strip()
        return f"ip:{client_ip}"

    if request.client and request.client.host:
        return f"ip:{request.client.host}"

    return "ip:anonymous"


class RateLimitMiddleware(BaseHTTPMiddleware):
    """
    ASGI middleware enforcing rate limits globally while attaching standard
    X-RateLimit headers to all HTTP responses.
    """
    def __init__(
        self,
        app: Any,
        limiter: Optional[InMemoryRateLimiter] = None,
        whitelist_paths: Optional[Set[str]] = None,
    ):
        super().__init__(app)
        self.limiter = limiter or global_rate_limiter
        self.whitelist_paths = whitelist_paths or {
            "/health",
            "/ready",
            "/live",
            "/api/health",
            "/docs",
            "/redoc",
            "/openapi.json",
            "/favicon.ico",
        }

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        # Skip whitelisted paths
        path = request.url.path
        if path in self.whitelist_paths or path.endswith(("/docs", "/redoc", "/openapi.json")):
            return await call_next(request)

        # Client identifier
        client_key = get_client_identifier(request)

        # Check rate limit
        status_info = await self.limiter.check(client_key)

        if status_info.is_exceeded:
            headers = {
                "X-RateLimit-Limit": str(status_info.limit),
                "X-RateLimit-Remaining": "0",
                "X-RateLimit-Reset": str(status_info.reset_epoch),
                "Retry-After": str(status_info.retry_after),
            }
            logger.warning("Rate limit exceeded for client %s on %s", client_key, path)
            return JSONResponse(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                content={
                    "error": {
                        "code": 429,
                        "type": "RateLimitExceeded",
                        "message": f"Too many requests. Limit is {status_info.limit} requests per minute.",
                        "retry_after": status_info.retry_after,
                    }
                },
                headers=headers,
            )

        response = await call_next(request)

        # Inject rate limit headers into successful response
        response.headers["X-RateLimit-Limit"] = str(status_info.limit)
        response.headers["X-RateLimit-Remaining"] = str(status_info.remaining)
        response.headers["X-RateLimit-Reset"] = str(status_info.reset_epoch)

        return response


class RouteRateLimiter:
    """
    FastAPI dependency for per-route rate limit customization.
    Example:
        @router.post("/heavy-job", dependencies=[Depends(RouteRateLimiter(5, 60))])
    """
    def __init__(self, times: int = 20, seconds: int = 60):
        self.limiter = InMemoryRateLimiter(requests_limit=times, window_seconds=seconds)

    async def __call__(self, request: Request) -> None:
        client_key = get_client_identifier(request)
        status_info = await self.limiter.check(client_key)
        if status_info.is_exceeded:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=f"Route rate limit exceeded: max {status_info.limit} calls per {self.limiter.window_seconds}s.",
                headers={"Retry-After": str(status_info.retry_after)},
            )


# -----------------------------------------------------------------------------
# Module Exports
# -----------------------------------------------------------------------------

__all__ = [
    "AuthenticatedUser",
    "TokenPayload",
    "RateLimitStatus",
    "InMemoryRateLimiter",
    "RateLimitMiddleware",
    "RouteRateLimiter",
    "global_rate_limiter",
    "create_access_token",
    "decode_access_token",
    "get_api_key",
    "authenticate_api_key",
    "authenticate_bearer_token",
    "get_current_user",
    "require_auth",
    "require_authenticated_user",
    "require_admin",
    "get_client_identifier",
]
