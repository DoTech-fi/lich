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
    client.cookies.set(mw.cookie_name, mw._generate_token())
    assert client.post("/write", headers={"X-CSRF-Token": token}).status_code == 403
    # cookie matches header -> allowed
    client.cookies.set(mw.cookie_name, token)
    assert client.post("/write", headers={"X-CSRF-Token": token}).status_code == 200


def _xff_app(**kw):
    from fastapi import FastAPI

    from lich_core.middleware import RateLimitMiddleware

    app = FastAPI()

    @app.get("/x")
    def x():
        return {"ok": True}

    app.add_middleware(RateLimitMiddleware, requests_per_minute=1, **kw)
    return app


def test_spoofed_xff_does_not_bypass_limit_without_trusted_proxy():
    client = TestClient(_xff_app())
    assert client.get("/x", headers={"X-Forwarded-For": "1.1.1.1"}).status_code == 200
    assert client.get("/x", headers={"X-Forwarded-For": "2.2.2.2"}).status_code == 429


def test_xff_honoured_only_from_trusted_proxy_rightmost_untrusted():
    # TestClient peer is "testclient" (not an IP) -> treat 'testclient' as untrusted unless we use a real peer
    from lich_core.middleware.rate_limit import _parse_networks, client_ip_from

    class Req:
        def __init__(self, peer, xff):
            from starlette.datastructures import Headers

            self.client = type("C", (), {"host": peer})()
            self.headers = Headers({"x-forwarded-for": xff})

    nets = _parse_networks(["10.0.0.0/8"])
    assert client_ip_from(Req("10.0.0.5", "9.9.9.9, 7.7.7.7, 10.0.0.9"), nets) == "7.7.7.7"
    assert client_ip_from(Req("8.8.8.8", "1.2.3.4"), nets) == "8.8.8.8"  # peer not trusted
    assert client_ip_from(Req("10.0.0.5", "garbage"), nets) == "10.0.0.5"


def test_table_cap_evicts_oldest_instead_of_locking_out_new_clients():
    from lich_core.middleware import RateLimitMiddleware

    mw = RateLimitMiddleware(None, requests_per_minute=5, max_tracked_clients=2)
    now = time.time()
    for ip in ("a", "b", "c"):
        assert mw._check_memory(ip, now) is not None
    assert len(mw.requests) == 2 and "c" in mw.requests and "a" not in mw.requests


def test_ipv6_collapsed_to_64_and_v4_mapped_unwrapped():
    from lich_core.middleware.rate_limit import _normalise_ip

    assert _normalise_ip("2001:db8::1") == _normalise_ip("2001:db8::ffff") == "2001:db8::/64"
    assert _normalise_ip("::ffff:1.2.3.4") == "1.2.3.4"
    assert _normalise_ip("testclient") == "testclient"


def test_multiple_xff_lines_are_combined():
    from starlette.datastructures import Headers

    from lich_core.middleware.rate_limit import _parse_networks, client_ip_from

    class Req:
        client = type("C", (), {"host": "10.0.0.5"})()
        headers = Headers(raw=[(b"x-forwarded-for", b"6.6.6.6"), (b"x-forwarded-for", b"7.7.7.7")])

    assert client_ip_from(Req, _parse_networks(["10.0.0.0/8"])) == "7.7.7.7"
