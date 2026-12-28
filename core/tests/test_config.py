import pathlib
import re

import pytest as _pytest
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


_EXAMPLE = next(pathlib.Path(__file__).resolve().parents[2].glob("template/*/.env.example"), None)


@_pytest.mark.skipif(_EXAMPLE is None, reason="template .env.example not found")
@_pytest.mark.parametrize("var,field", [("JWT_SECRET_KEY", "jwt_secret_key"), ("SECRET_KEY", "secret_key")])
def test_every_env_example_secret_is_rejected_in_production(var, field):
    text = _EXAMPLE.read_text()
    value = re.search(rf"^{var}=(.*)$", text, re.M).group(1).strip()
    kwargs = {"environment": "production", "secret_key": "a" * 64, "jwt_secret_key": "b" * 64}
    kwargs[field] = value
    with _pytest.raises(LichConfigError):
        LichSettings(_env_file=None, **kwargs).validate_secrets()


@_pytest.mark.parametrize("value", ["dev-secret-key-change-in-production", "Your_Secret_Key", "short"])
def test_known_defaults_and_short_secrets_rejected(value):
    with _pytest.raises(LichConfigError):
        LichSettings(_env_file=None, environment="production", secret_key="a" * 64, jwt_secret_key=value).validate_secrets()


def test_keycloak_issuer_defaults_empty_and_reads_env(monkeypatch):
    assert LichSettings(_env_file=None).keycloak_issuer == ""
    monkeypatch.setenv("KEYCLOAK_ISSUER", "https://id.example.com/realms/app")
    assert LichSettings(_env_file=None).keycloak_issuer == "https://id.example.com/realms/app"


def test_unrecognised_environment_fails_closed():
    import pytest
    from lich_core.errors import LichConfigError

    for env in ("prod", "staging", "", "Production "):
        with pytest.raises(LichConfigError):
            LichSettings(_env_file=None, environment=env).validate_secrets()
