"""
CSRF Protection Middleware - Protect against Cross-Site Request Forgery.

Signed double-submit cookie (``__Host-`` prefixed: Secure, Path=/, no Domain, so sibling subdomains
cannot plant it). Not bound to a user session: apps that need that should also check Origin /
Sec-Fetch-Site on unsafe methods.

To enable, add to main.py:
    from lich_core.middleware import CSRFMiddleware
    app.add_middleware(CSRFMiddleware, secret_key=settings.secret_key)
"""
import secrets
import hashlib
import hmac
from typing import Callable
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response, JSONResponse


class CSRFMiddleware(BaseHTTPMiddleware):
    """
    CSRF Protection Middleware.

    Generates and validates CSRF tokens for state-changing requests.
    Tokens are passed via X-CSRF-Token header or _csrf_token form field.

    Safe methods (GET, HEAD, OPTIONS) are exempt from CSRF validation.

    Usage:
        app.add_middleware(CSRFMiddleware, secret_key="your-secret-key")

    Client-side:
        1. Get token from /api/csrf-token endpoint
        2. Include X-CSRF-Token header in POST/PUT/DELETE requests
    """

    SAFE_METHODS = {"GET", "HEAD", "OPTIONS", "TRACE"}
    TOKEN_LENGTH = 32

    def __init__(
        self,
        app,
        secret_key: str,
        header_name: str = "X-CSRF-Token",
        cookie_name: str = "__Host-csrf_token",
        exempt_paths: list = None,
    ):
        super().__init__(app)
        self.secret_key = secret_key.encode()
        self.header_name = header_name
        self.cookie_name = cookie_name
        self.exempt_paths = exempt_paths or ["/health", "/api/health", "/api/docs"]

    def _generate_token(self) -> str:
        """Generate a new CSRF token."""
        random_bytes = secrets.token_bytes(self.TOKEN_LENGTH)
        signature = hmac.new(self.secret_key, random_bytes, hashlib.sha256).hexdigest()
        return f"{random_bytes.hex()}.{signature}"

    def _validate_token(self, token: str) -> bool:
        """Validate a CSRF token."""
        try:
            token_data, signature = token.rsplit(".", 1)
            random_bytes = bytes.fromhex(token_data)
            expected_signature = hmac.new(self.secret_key, random_bytes, hashlib.sha256).hexdigest()
            return hmac.compare_digest(signature, expected_signature)
        except (ValueError, AttributeError):
            return False

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        # Skip for safe methods
        if request.method in self.SAFE_METHODS:
            response = await call_next(request)
            return response

        # Skip for exempt paths
        if any(request.url.path.startswith(path) for path in self.exempt_paths):
            response = await call_next(request)
            return response

        # Get token from header or form data
        token = request.headers.get(self.header_name)

        if not token:
            # Try to get from form data
            content_type = request.headers.get("content-type", "")
            if "application/x-www-form-urlencoded" in content_type:
                form = await request.form()
                token = form.get("_csrf_token")

        # Validate token
        # Double-submit cookie: the header/form token must equal the browser's cookie AND carry a valid signature,
        # so a token minted for one browser cannot be replayed from another.
        cookie_token = request.cookies.get(self.cookie_name)
        if (
            not token
            or not cookie_token
            or not hmac.compare_digest(token, cookie_token)
            or not self._validate_token(token)
        ):
            return JSONResponse(
                status_code=403,
                content={"detail": "CSRF token missing or invalid"}
            )

        response = await call_next(request)
        return response


# Endpoint to get CSRF token - add to your routes
def get_csrf_router(secret_key: str):
    """Get a router with CSRF token endpoint."""
    from fastapi import APIRouter

    router = APIRouter(tags=["Security"])
    middleware = CSRFMiddleware(None, secret_key)

    @router.get("/csrf-token")
    async def get_csrf_token():
        """Get a new CSRF token; also sets it as a cookie (double-submit)."""
        from fastapi.responses import JSONResponse as _JSON

        token = middleware._generate_token()
        response = _JSON({"csrf_token": token})
        response.set_cookie(
            middleware.cookie_name, token, secure=True, samesite="lax", httponly=False, path="/"
        )
        return response

    return router
