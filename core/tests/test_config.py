import pytest

from lich_core.config import LichSettings
from lich_core.errors import LichConfigError


def test_defaults_load_without_env():
    s = LichSettings()
    assert s.environment == "development"
    assert s.api_prefix == "/api/v1"
    assert s.database_url.startswith("postgresql+asyncpg://")
    assert s.redis_url.startswith("redis://")


def test_env_override(monkeypatch):
    monkeypatch.setenv("DB_HOST", "db.internal")
    s = LichSettings()
    assert "db.internal" in s.database_url


def test_validate_secrets_passes_in_development():
    LichSettings(environment="development").validate_secrets()  # no raise


def test_validate_secrets_raises_in_production_with_defaults():
    s = LichSettings(environment="production")
    with pytest.raises(LichConfigError) as exc:
        s.validate_secrets()
    msg = str(exc.value)
    assert "secret_key" in msg and "jwt_secret_key" in msg


def test_production_keycloak_does_not_demand_jwt_secret():
    s = LichSettings(environment="Production", auth_strategy="keycloak", secret_key="x" * 43)
    s.validate_secrets()  # no raise: case-insensitive env, jwt key irrelevant


def test_mongodb_url_uses_admin_auth_source():
    assert LichSettings().mongodb_url.endswith("?authSource=admin")


def test_validate_secrets_ok_in_production_with_real_secrets():
    s = LichSettings(
        environment="production",
        secret_key="x" * 43,
        jwt_secret_key="y" * 43,
    )
    s.validate_secrets()  # no raise
