"""
API Middleware Package

Rate limiting, security headers and CSRF protection live in lich-core
(security headers + rate limiting are ON by default in create_app()).
This package keeps the project-local, opt-in middlewares:
    - RequestLoggingMiddleware: Log all requests
    - TimingMiddleware: Add response timing
    - AuditMiddleware / SanitizeMiddleware

To enable, add to main.py:
    from lich_core.middleware import CSRFMiddleware   # opt-in, double-submit cookie
    from api.middleware.logging import RequestLoggingMiddleware
    from api.middleware.timing import TimingMiddleware

    # Add middlewares (order matters - first added = outermost)
    app.add_middleware(TimingMiddleware)
    app.add_middleware(RequestLoggingMiddleware)
    app.add_middleware(CSRFMiddleware, secret_key=settings.secret_key)
"""
