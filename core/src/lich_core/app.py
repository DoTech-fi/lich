"""create_app() — the lich-core application factory (inversion of control).

    from lich_core import create_app, LichSettings

    app = create_app(LichSettings(), routers=[users_router], on_startup=[init_db])
"""
from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import Awaitable, Callable, Optional, Sequence

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from starlette.responses import JSONResponse

from lich_core.config import LichSettings
from lich_core.container import Container
from lich_core.errors import AppException
from lich_core.middleware import RateLimitMiddleware, SecurityHeadersMiddleware

StartupHook = Callable[[Container], Awaitable[None]]


@dataclass
class MiddlewareConfig:
    """Which built-in middleware create_app wires. Secure defaults."""

    security_headers: bool = True
    rate_limit_per_minute: Optional[int] = 60
    rate_limit_redis_url: Optional[str] = None
    # CIDRs/IPs of reverse proxies whose X-Forwarded-For may be trusted (defaults to settings.trusted_proxies)
    trusted_proxies: Optional[Sequence[str]] = None


def create_app(
    settings: Optional[LichSettings] = None,
    *,
    routers: Sequence = (),
    container: Optional[Container] = None,
    on_startup: Sequence[StartupHook] = (),
    on_shutdown: Sequence[StartupHook] = (),
    middleware: Optional[MiddlewareConfig] = None,
    discover_plugins: bool = True,
    title: Optional[str] = None,
) -> FastAPI:
    settings = settings or LichSettings()
    container = container or Container()
    middleware = middleware or MiddlewareConfig()
    container.register(LichSettings, settings)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        settings.validate_secrets()  # crash-at-boot guard, never in a request
        for hook in on_startup:
            await hook(container)
        yield
        for hook in on_shutdown:
            await hook(container)

    app = FastAPI(
        title=title or f"{settings.project_name} API",
        docs_url="/api/docs",
        redoc_url="/api/redoc",
        openapi_url="/api/openapi.json",
        lifespan=lifespan,
    )
    app.state.container = container
    app.state.settings = settings

    # Middleware — order matters: added last runs first.
    if middleware.rate_limit_per_minute:
        app.add_middleware(
            RateLimitMiddleware,
            requests_per_minute=middleware.rate_limit_per_minute,
            redis_url=middleware.rate_limit_redis_url,
            trusted_proxies=(
                middleware.trusted_proxies
                if middleware.trusted_proxies is not None
                else settings.trusted_proxies
            ),
        )
    if middleware.security_headers:
        app.add_middleware(SecurityHeadersMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(AppException)
    async def app_exception_handler(request: Request, exc: AppException):
        return JSONResponse(status_code=exc.status_code, content=exc.to_dict())

    @app.get("/health")
    @app.get("/api/health")
    async def health_check():
        return {"status": "healthy", "service": settings.project_name}

    # [v1.15.3] template main.py serves /ready and tests/test_api_integration.py asserts it
    @app.get("/ready")
    @app.get("/api/ready")
    async def readiness_check():
        return {"status": "ready", "service": settings.project_name}

    for router in routers:
        app.include_router(router, prefix=settings.api_prefix)

    if discover_plugins:
        from lich_core.plugins import load_plugins

        load_plugins(app, container)

    return app
