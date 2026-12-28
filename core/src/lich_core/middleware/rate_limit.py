"""
Rate Limit Middleware - Prevent API abuse.

In-memory fixed-window limiter with idle-IP eviction (default), or Redis-backed
fixed window when ``redis_url`` is provided (multi-worker safe).

Usage:
    app.add_middleware(RateLimitMiddleware, requests_per_minute=60)
    app.add_middleware(RateLimitMiddleware, requests_per_minute=60, redis_url="redis://redis:6379/0")
"""
import logging
import time
from typing import Callable, Dict, List, Optional

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

logger = logging.getLogger("lich_core.rate_limit")

EXEMPT_PATHS = ("/health", "/api/health", "/ready", "/api/ready")


def client_ip_from(request: Request) -> str:
    """Original client IP, honoring X-Forwarded-For behind Traefik/Nginx."""
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Trusts the first X-Forwarded-For hop; proxies must overwrite that header."""

    def __init__(
        self,
        app,
        requests_per_minute: int = 60,
        redis_url: Optional[str] = None,
        sweep_interval_seconds: int = 60,
    ):
        super().__init__(app)
        self.requests_per_minute = requests_per_minute
        self.requests: Dict[str, List[float]] = {}
        self._redis = None
        self._redis_url = redis_url
        self._sweep_interval = sweep_interval_seconds
        self._last_sweep = time.time()

    def _sweep(self, now: float) -> None:
        """Evict IPs with no requests in the last window (fixes unbounded growth)."""
        minute_ago = now - 60
        stale = [ip for ip, stamps in self.requests.items() if not stamps or stamps[-1] <= minute_ago]
        for ip in stale:
            del self.requests[ip]
        self._last_sweep = now

    async def _check_redis(self, client_ip: str) -> Optional[int]:
        """Fixed-window count via Redis INCR+EXPIRE. Returns remaining, or None if over limit."""
        if self._redis is None:
            import redis.asyncio as aioredis  # requires lich-core[redis]

            self._redis = aioredis.from_url(self._redis_url)
        window = int(time.time() // 60)
        key = f"lich:ratelimit:{client_ip}:{window}"
        count = await self._redis.incr(key)
        if count == 1:
            await self._redis.expire(key, 90)
        if count > self.requests_per_minute:
            return None
        return self.requests_per_minute - count

    def _check_memory(self, client_ip: str, now: float) -> Optional[int]:
        if now - self._last_sweep >= self._sweep_interval:
            self._sweep(now)
        minute_ago = now - 60
        stamps = [t for t in self.requests.get(client_ip, []) if t > minute_ago]
        if len(stamps) >= self.requests_per_minute:
            self.requests[client_ip] = stamps
            return None
        stamps.append(now)
        self.requests[client_ip] = stamps
        return self.requests_per_minute - len(stamps)

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        if request.url.path in EXEMPT_PATHS:
            return await call_next(request)

        client_ip = client_ip_from(request)
        if self._redis_url:
            try:
                remaining = await self._check_redis(client_ip)
            except Exception:  # Redis down must not take the API down: fail open
                logger.exception("rate limit Redis check failed; allowing request")
                remaining = self.requests_per_minute
        else:
            remaining = self._check_memory(client_ip, time.time())

        if remaining is None:
            return JSONResponse(
                status_code=429,
                content={"detail": "Too many requests", "retry_after": 60},
                headers={"Retry-After": "60"},
            )

        response = await call_next(request)
        response.headers["X-RateLimit-Limit"] = str(self.requests_per_minute)
        response.headers["X-RateLimit-Remaining"] = str(remaining)
        return response
