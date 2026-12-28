import time

from fastapi import FastAPI
from fastapi.testclient import TestClient

from lich_core.middleware import (
    CSRFMiddleware,
    RateLimitMiddleware,
    SecurityHeadersMiddleware,
)


def make_app(**middleware):
    app = FastAPI()

    @app.get("/ping")
    async def ping():
        return {"ok": True}

    @app.post("/write")
    async def write():
        return {"ok": True}

    for cls, kwargs in middleware.values():
        app.add_middleware(cls, **kwargs)
    return app


def test_security_headers_present():
    app = make_app(sec=(SecurityHeadersMiddleware, {}))
    r = TestClient(app).get("/ping")
    assert r.headers["X-Content-Type-Options"] == "nosniff"
    assert r.headers["X-Frame-Options"] == "DENY"
    assert "Permissions-Policy" in r.headers


def test_rate_limit_429_after_limit():
    app = make_app(rl=(RateLimitMiddleware, {"requests_per_minute": 3}))
    client = TestClient(app)
    for _ in range(3):
        assert client.get("/ping").status_code == 200
    r = client.get("/ping")
    assert r.status_code == 429
    assert r.headers["Retry-After"] == "60"


def test_rate_limit_evicts_idle_ips():
    mw = RateLimitMiddleware(None, requests_per_minute=5, sweep_interval_seconds=0)
    mw.requests["1.2.3.4"] = [time.time() - 120]  # stale entry
    mw.requests["5.6.7.8"] = [time.time()]        # active entry survives
    mw._sweep(now=time.time())
    assert "1.2.3.4" not in mw.requests
    assert "5.6.7.8" in mw.requests


def test_sweep_is_throttled():
    # ported from template tests/test_rate_limit.py (v1.13+): no sweep inside the interval
    mw = RateLimitMiddleware(None, requests_per_minute=5, sweep_interval_seconds=60)
    mw.requests["1.2.3.4"] = [time.time() - 120]
    mw._check_memory("9.9.9.9", time.time())  # triggers sweep only if interval elapsed
    assert "1.2.3.4" in mw.requests


def test_csrf_blocks_unsafe_without_token_and_allows_get():
    app = make_app(csrf=(CSRFMiddleware, {"secret_key": "test-secret"}))
    client = TestClient(app)
    assert client.get("/ping").status_code == 200
    assert client.post("/write").status_code == 403


def test_csrf_roundtrip():
    mw = CSRFMiddleware(None, secret_key="test-secret")
    token = mw._generate_token()
    assert mw._validate_token(token) is True
    assert mw._validate_token(token + "tampered") is False


def test_redis_failure_fails_open():
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from lich_core.middleware import RateLimitMiddleware

    app = FastAPI()

    @app.get("/x")
    def x():
        return {"ok": True}

    app.add_middleware(RateLimitMiddleware, requests_per_minute=1, redis_url="redis://127.0.0.1:1/0")
    client = TestClient(app)
    assert client.get("/x").status_code == 200
    assert client.get("/x").status_code == 200


def test_csrf_requires_matching_cookie():
    app = make_app(csrf=(CSRFMiddleware, {"secret_key": "test-secret"}))
    client = TestClient(app)
    mw = CSRFMiddleware(None, secret_key="test-secret")
    token = mw._generate_token()
    # valid signature but no cookie -> replay from another browser is rejected
    assert client.post("/write", headers={"X-CSRF-Token": token}).status_code == 403
    # cookie differs from header -> rejected
    client.cookies.set("csrf_token", mw._generate_token())
    assert client.post("/write", headers={"X-CSRF-Token": token}).status_code == 403
    # cookie matches header -> allowed
    client.cookies.set("csrf_token", token)
    assert client.post("/write", headers={"X-CSRF-Token": token}).status_code == 200
