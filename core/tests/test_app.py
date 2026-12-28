from fastapi import APIRouter
from fastapi.testclient import TestClient

import pytest

from lich_core import Container, LichSettings
from lich_core.app import create_app
from lich_core.errors import LichConfigError, NotFoundError


def test_health_endpoints():
    app = create_app(LichSettings(), discover_plugins=False)
    client = TestClient(app)
    assert client.get("/health").json()["status"] == "healthy"
    assert client.get("/api/health").json()["status"] == "healthy"


def test_routers_mounted_under_prefix():
    router = APIRouter()

    @router.get("/things")
    async def things():
        return []

    app = create_app(LichSettings(), routers=[router], discover_plugins=False)
    assert TestClient(app).get("/api/v1/things").status_code == 200


def test_app_exception_becomes_json():
    router = APIRouter()

    @router.get("/boom")
    async def boom():
        raise NotFoundError("Widget", "w-1")

    app = create_app(LichSettings(), routers=[router], discover_plugins=False)
    r = TestClient(app).get("/api/v1/boom")
    assert r.status_code == 404
    assert r.json()["error"]["code"] == "NOT_FOUND"


def test_security_headers_on_by_default():
    app = create_app(LichSettings(), discover_plugins=False)
    r = TestClient(app).get("/health")
    assert r.headers["X-Content-Type-Options"] == "nosniff"


def test_production_with_default_secrets_refuses_to_boot():
    app = create_app(LichSettings(environment="production"), discover_plugins=False)
    with pytest.raises(LichConfigError):
        with TestClient(app):  # enters lifespan
            pass


def test_startup_hook_receives_container():
    seen = {}

    async def hook(container: Container):
        seen["container"] = container

    app = create_app(LichSettings(), on_startup=[hook], discover_plugins=False)
    with TestClient(app):
        pass
    assert isinstance(seen["container"], Container)


def test_readiness_endpoints():
    client = TestClient(create_app(discover_plugins=False))
    for path in ('/ready', '/api/ready'):
        assert client.get(path).json()['status'] == 'ready'


def test_custom_api_prefix():
    router = APIRouter(prefix='/v1')

    @router.get('/things')
    async def things():
        return []

    client = TestClient(create_app(LichSettings(api_prefix='/api'), routers=[router], discover_plugins=False))
    assert client.get('/api/v1/things').status_code == 200
