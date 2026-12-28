"""
Rate Limit Middleware - Prevent API abuse.

In-memory fixed-window limiter with idle-IP eviction (default), or Redis-backed
fixed window when ``redis_url`` is provided (multi-worker safe).

Usage:
    app.add_middleware(RateLimitMiddleware, requests_per_minute=60)
    app.add_middleware(RateLimitMiddleware, requests_per_minute=60, redis_url="redis://redis:6379/0")
"""
import ipaddress
import logging
import time
from typing import Callable, Dict, List, Optional, Sequence

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

logger = logging.getLogger("lich_core.rate_limit")

EXEMPT_PATHS = ("/health", "/api/health", "/ready", "/api/ready")


def _parse_networks(trusted: Sequence[str]):
    return [ipaddress.ip_network(t, strict=False) for t in trusted]


def _normalise_ip(addr: str) -> str:
    """Canonical rate-limit key: unwrap IPv4-mapped IPv6, collapse IPv6 to its /64 (one host rotates
    through a whole /64). Non-IP strings (e.g. 'unknown', test peers) are returned unchanged."""
    try:
        ip = ipaddress.ip_address(addr)
    except ValueError:
        return addr
    if isinstance(ip, ipaddress.IPv6Address):
        if ip.ipv4_mapped:
            return str(ip.ipv4_mapped)
        return str(ipaddress.ip_network(f"{ip}/64", strict=False))
    return str(ip)


def client_ip_from(request: Request, trusted_networks=()) -> str:
    """Client IP for rate limiting.

    X-Forwarded-For is honoured ONLY when the direct peer is a trusted proxy, and then the
    right-most address that is not itself a trusted proxy is used (left-most entries are
    client-controlled and spoofable). Without trusted proxies the socket peer is used.
    """
    peer = request.client.host if request.client else "unknown"
    if not trusted_networks:
        return _normalise_ip(peer)

    def is_trusted(addr: str) -> bool:
        try:
            ip = ipaddress.ip_address(addr)
        except ValueError:
            return False
        return any(ip in net for net in trusted_networks)

    if not is_trusted(peer):
        return _normalise_ip(peer)
    # Several X-Forwarded-For lines are equivalent to one comma-joined line (RFC 9110 5.3).
    forwarded = ",".join(request.headers.getlist("x-forwarded-for"))
    for hop in reversed([h.strip() for h in forwarded.split(",") if h.strip()]):
        try:
            ipaddress.ip_address(hop)
        except ValueError:
            return _normalise_ip(peer)  # malformed header: fall back to the proxy's own address
        if not is_trusted(hop):
            return _normalise_ip(hop)
    return _normalise_ip(peer)


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Fixed-window rate limiter keyed by client IP (see client_ip_from for proxy handling)."""

    def __init__(
        self,
        app,
        requests_per_minute: int = 60,
        redis_url: Optional[str] = None,
        sweep_interval_seconds: int = 60,
        trusted_proxies: Sequence[str] = (),
        max_tracked_clients: int = 100_000,
    ):
        super().__init__(app)
        self.requests_per_minute = requests_per_minute
        self.requests: Dict[str, List[float]] = {}
        self._redis = None
        self._redis_url = redis_url
        self._sweep_interval = sweep_interval_seconds
        self._trusted = _parse_networks(trusted_proxies)
        self._max_clients = max_tracked_clients
        self._warned_xff = False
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
        if client_ip not in self.requests and len(self.requests) >= self._max_clients:
            # Table full: drop idle entries (throttled by the interval check above), then evict the
            # least-recently-seen client so new clients are never locked out.
            if now - self._last_sweep >= 1:  # at most one full scan per second
                self._sweep(now)
            while len(self.requests) >= self._max_clients:
                del self.requests[next(iter(self.requests))]
        stamps = [t for t in self.requests.pop(client_ip, []) if t > minute_ago]  # pop+reinsert = LRU order
        if len(stamps) >= self.requests_per_minute:
            self.requests[client_ip] = stamps
            return None
        stamps.append(now)
        self.requests[client_ip] = stamps
        return self.requests_per_minute - len(stamps)

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        if request.url.path in EXEMPT_PATHS:
            return await call_next(request)

        if not self._trusted and not self._warned_xff and request.headers.get("x-forwarded-for"):
            self._warned_xff = True
            logger.warning(
                "X-Forwarded-For present but TRUSTED_PROXIES is empty: rate limiting keys on the proxy address, "
                "so all clients behind it share one bucket. Set TRUSTED_PROXIES to your proxy network."
            )
        client_ip = client_ip_from(request, self._trusted)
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
