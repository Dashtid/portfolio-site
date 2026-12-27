"""
Rate limiting middleware using SlowAPI

Provides configurable rate limiting for API endpoints with different limits
for public and authenticated endpoints.
"""

import ipaddress

from slowapi import Limiter
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import _get_route_name
from slowapi.wrappers import LimitGroup
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from app.config import settings
from app.core.ip_utils import get_client_ip
from app.core.security import decode_token
from app.middleware.matched_route import matched_route
from app.utils.ip_hash import hash_ip
from app.utils.logger import get_logger

logger = get_logger(__name__)


def _ip_bucket(ip: str) -> str:
    """The rate-limit key for a client address: an IPv6 client's whole /64.

    An IPv6 subscriber is usually handed a /64 and can send from any
    address in it, so a per-address key let one client rotate buckets.
    IPv4 (and IPv4-mapped) addresses stay per address.
    """
    try:
        addr = ipaddress.ip_address(ip)
    except ValueError:
        return ip
    if isinstance(addr, ipaddress.IPv6Address) and addr.ipv4_mapped is None:
        return str(ipaddress.ip_network(f"{addr}/64", strict=False))
    return ip


def get_user_or_ip(request: Request) -> str:
    """
    Get rate limit key based on authenticated user ID or client IP.

    The client IP keys per address, an IPv6 client per /64 (_ip_bucket).
    Only tokens that pass signature verification earn their own bucket,
    keyed by the token subject. The previous implementation hashed the
    raw header/cookie value without validating it, so a client rotating
    a junk `Authorization: Bearer <random>` header (or access_token
    cookie) minted a fresh bucket per request — a trivial bypass of
    every limit, including the auth brute-force one. Invalid or absent
    tokens now always fall through to the client IP.
    """
    # Check for authenticated user in request state
    if hasattr(request.state, "user") and request.state.user:
        return f"user:{request.state.user.id}"

    # Verified JWT (header or HTTP-only cookie): key by subject, which is
    # stable across token refreshes — a per-token hash would hand out a
    # fresh budget on every rotation.
    token: str | None = None
    auth_header = request.headers.get("Authorization")
    if auth_header and auth_header.startswith("Bearer "):
        token = auth_header.removeprefix("Bearer ").strip()
    else:
        token = request.cookies.get("access_token")

    if token:
        payload = decode_token(token)
        subject = payload.get("sub") if payload else None
        if subject:
            return f"user:{subject}"

    return _ip_bucket(get_client_ip(request))


# Create limiter instance with configurable defaults
limiter = Limiter(
    key_func=get_user_or_ip,
    default_limits=[settings.RATE_LIMIT_DEFAULT]
    if hasattr(settings, "RATE_LIMIT_DEFAULT")
    else ["100/minute"],
    storage_uri=getattr(settings, "RATE_LIMIT_STORAGE_URI", None),
    strategy="fixed-window",
    headers_enabled=False,  # Disable header injection to avoid response issues
    key_style="endpoint",  # Per route: per URL, each new id in a path opened a new window
)


async def rate_limit_exceeded_handler(request: Request, exc: RateLimitExceeded) -> JSONResponse:
    """
    Custom handler for rate limit exceeded errors.

    Returns a JSON response with retry-after information.
    """

    # Safely parse retry_after from exception detail
    retry_after = "60"  # Default fallback
    try:
        if exc.detail:
            # Try to extract time from "rate limit exceeded" message
            parts = exc.detail.split("rate limit exceeded")
            if len(parts) > 1:
                retry_after = parts[-1].strip() or "60"
    except (AttributeError, IndexError):
        pass  # Keep default

    # Bump a process-local counter so the admin /metrics endpoint
    # can surface rate-limit pressure without a log query. Imported lazily
    # to avoid a circular import (middleware/__init__.py imports both).
    try:
        from app.middleware.performance import metrics as _metrics  # noqa: PLC0415

        _metrics.incr("rate_limit.hits")
        _metrics.incr(f"rate_limit.hits.{request.method.lower()}")
    except Exception:
        # Counter bumping must never break the actual rate-limit response.
        pass

    logger.warning(
        "Rate limit exceeded",
        extra={
            # A keyed digest of the address (app/utils/ip_hash.py), never the address.
            "client_ip_hash": hash_ip(get_client_ip(request)),
            "path": request.url.path,
            "method": request.method,
            "limit": str(exc.detail) if exc.detail else "unknown",
        },
    )

    # Safely extract numeric retry value for header
    retry_header = "60"  # Default fallback
    try:
        if retry_after:
            parts = retry_after.split()
            if parts:
                retry_header = parts[-1]
    except (AttributeError, IndexError):
        pass  # Keep default

    return JSONResponse(
        status_code=429,
        content={
            "detail": "Rate limit exceeded. Please try again later.",
            "retry_after": retry_after,
        },
        headers={
            "Retry-After": retry_header,
            "X-RateLimit-Limit": str(exc.detail) if exc.detail else "",
        },
    )


# Predefined rate limit decorators for common use cases
# Usage: @rate_limit_auth on auth endpoints
rate_limit_auth = limiter.limit(
    getattr(settings, "RATE_LIMIT_AUTH", "5/minute"),
    error_message="Too many authentication attempts. Please try again later.",
)

# Usage: @rate_limit_api on general API endpoints
rate_limit_api = limiter.limit(
    getattr(settings, "RATE_LIMIT_API", "60/minute"),
    error_message="API rate limit exceeded. Please try again later.",
)

# Usage: @rate_limit_public on public read-only endpoints
rate_limit_public = limiter.limit(
    getattr(settings, "RATE_LIMIT_PUBLIC", "120/minute"),
    error_message="Too many requests. Please try again later.",
)

# The default limit, in one window per client, for requests that match no
# route endpoint: the /static and /media mounts and unknown paths.
UNROUTED_LIMITS = list(
    LimitGroup(
        settings.RATE_LIMIT_DEFAULT, get_user_or_ip, "unrouted", False, None, None, None, 1, False
    )
)


def _check_unrouted_limit(request: Request) -> None:
    key = get_user_or_ip(request)
    for lim in UNROUTED_LIMITS:
        if not limiter.limiter.hit(lim.limit, key, lim.scope):
            raise RateLimitExceeded(lim)


class RouteLimitMiddleware:
    """Check every request against its rate limit, before any body is read.

    A route with a limit decorator gets the decorator's limits, any other
    route RATE_LIMIT_DEFAULT, both counted per client and route. A request
    that no route endpoint answers, one to a static mount included, gets
    UNROUTED_LIMITS.

    The decorator alone would check only once FastAPI has parsed the body and
    solved the dependencies: a request that failed validation or
    authentication would never count, and one over the limit would be parsed
    before its 429. So its check runs here, and the request is marked as
    checked, which the decorator honours: nothing is counted twice.

    This takes the place of slowapi's own middleware. That one looks for an
    endpoint on each entry of app.routes, where FastAPI 0.137 and later keep
    one entry without an endpoint per included router, and it lets a request
    it finds no endpoint for through without a limit.
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http" and limiter.enabled:
            route = matched_route(scope)
            handler = route.endpoint if route is not None else None
            request = Request(scope, receive)
            try:
                if handler is None:
                    _check_unrouted_limit(request)
                elif _get_route_name(handler) in limiter._route_limits:
                    limiter._check_request_limit(request, handler, False)
                    request.state._rate_limiting_complete = True
                else:
                    limiter._check_request_limit(request, handler, True)
            except RateLimitExceeded as exc:
                response = await rate_limit_exceeded_handler(request, exc)
                await response(scope, receive, send)
                return
        await self.app(scope, receive, send)
