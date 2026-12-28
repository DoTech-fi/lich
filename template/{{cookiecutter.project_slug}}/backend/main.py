"""
{{ cookiecutter.project_name }} - Backend API
FastAPI application with Lich Architecture (runtime provided by lich-core)
"""
import uvicorn
from lich_core import create_app

from pkg.config.settings import settings
from api.http import router as api_router
from internal.bootstrap import startup, shutdown

app = create_app(
    settings,
    routers=[api_router],
    on_startup=[startup],
    on_shutdown=[shutdown],
    title="{{ cookiecutter.project_name }} API",
)

# ============================================================
# OPTIONAL MIDDLEWARES - uncomment to enable
# (security headers + rate limiting are ON by default in create_app;
#  behind a reverse proxy set TRUSTED_PROXIES so rate limiting sees real client IPs)
# ============================================================
# from lich_core.middleware import CSRFMiddleware
# app.add_middleware(CSRFMiddleware, secret_key=settings.secret_key)
# from api.middleware.timing import TimingMiddleware
# app.add_middleware(TimingMiddleware)
# from api.middleware.logging import RequestLoggingMiddleware
# app.add_middleware(RequestLoggingMiddleware)
# from api.middleware.audit import AuditMiddleware
# app.add_middleware(AuditMiddleware)
# from api.middleware.sanitize import SanitizeMiddleware
# app.add_middleware(SanitizeMiddleware)


if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host=settings.api_host,
        port=settings.api_port,
        reload=settings.debug,
    )
