"""
Settings configuration using Pydantic Settings.
All configuration is loaded from environment variables.

Projects subclass ``LichSettings`` to add domain fields and override defaults:

    class Settings(LichSettings):
        project_name: str = "myapp"

``create_app()`` calls ``validate_secrets()`` during startup — a production
deployment with default secrets refuses to boot (LichConfigError).
"""
from typing import List

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

from lich_core.errors import LichConfigError

_PLACEHOLDER = "change-me"
_LOCAL_ENVIRONMENTS = frozenset({"development", "dev", "local", "test", "testing"})
# Normalised (lowercase, "_" -> "-") substrings that mark a shipped/example secret.
_PLACEHOLDER_MARKERS = (
    "change-me",
    "change-in-production",
    "your-secret-key",
    "your-client-secret",
    "dev-secret",
)
_MIN_SECRET_LENGTH = 32


def _is_placeholder(value: str) -> bool:
    normalised = value.lower().replace("_", "-")
    return any(marker in normalised for marker in _PLACEHOLDER_MARKERS)


class LichSettings(BaseSettings):
    """Application settings loaded from environment."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", case_sensitive=False)

    # Project
    project_name: str = Field(default="lich-app")
    environment: str = Field(default="development")
    debug: bool = Field(default=True)

    # API
    api_host: str = Field(default="0.0.0.0")
    api_port: int = Field(default=8000)
    api_prefix: str = Field(default="/api/v1")

    # Reverse proxies (IPs/CIDRs) allowed to set X-Forwarded-For, e.g. TRUSTED_PROXIES='["172.16.0.0/12"]'
    trusted_proxies: List[str] = Field(default=[])

    # CORS
    cors_origins: List[str] = Field(
        default=["http://localhost:3000", "http://localhost:3002", "http://localhost:4321"]
    )

    # PostgreSQL (used when the project installs lich-core[postgres])
    db_host: str = Field(default="localhost")
    db_port: int = Field(default=5432)
    db_user: str = Field(default="app")
    db_password: str = Field(default="app_secret")
    db_name: str = Field(default="app")

    # MongoDB (used when the project installs lich-core[mongo])
    mongodb_host: str = Field(default="localhost")
    mongodb_port: int = Field(default=27017)
    mongodb_user: str = Field(default="app")
    mongodb_password: str = Field(default="app_secret")
    mongodb_db: str = Field(default="app")

    # Redis
    redis_host: str = Field(default="localhost")
    redis_port: int = Field(default=6379)
    redis_password: str = Field(default="")

    # Keycloak
    keycloak_url: str = Field(default="http://localhost:8080")
    keycloak_realm: str = Field(default="app")
    keycloak_client_id: str = Field(default="app-web")
    keycloak_client_secret: str = Field(default="")
    # Token issuer ("iss" claim). Empty = f"{keycloak_url}/realms/{keycloak_realm}"; set when the
    # public issuer URL differs from the internal keycloak_url used to fetch JWKS.
    keycloak_issuer: str = Field(default="")

    # JWT
    jwt_secret_key: str = Field(default=f"your-secret-key-{_PLACEHOLDER}")
    jwt_algorithm: str = Field(default="HS256")
    jwt_access_token_expire_minutes: int = Field(default=30)
    jwt_refresh_token_expire_days: int = Field(default=7)

    # Google OAuth
    google_client_id: str = Field(default="")
    google_client_secret: str = Field(default="")
    google_redirect_uri: str = Field(default="http://localhost:3000/auth/google/callback")

    # Logging
    log_level: str = Field(default="INFO")
    log_format: str = Field(default="text")

    # Security
    secret_key: str = Field(default=f"your-secret-key-{_PLACEHOLDER}-in-production")

    # Which auth strategy the project uses; drives which secrets the production guard demands.
    # Template subclass pins this to the cookiecutter choice (jwt_builtin | keycloak | auth_proxy | none).
    auth_strategy: str = Field(default="jwt_builtin")

    @property
    def database_url(self) -> str:
        """Build async PostgreSQL URL."""
        return (
            f"postgresql+asyncpg://{self.db_user}:{self.db_password}"
            f"@{self.db_host}:{self.db_port}/{self.db_name}"
        )

    @property
    def mongodb_url(self) -> str:
        """Build MongoDB URL."""
        return (
            f"mongodb://{self.mongodb_user}:{self.mongodb_password}"
            f"@{self.mongodb_host}:{self.mongodb_port}/{self.mongodb_db}?authSource=admin"
        )

    @property
    def redis_url(self) -> str:
        """Build Redis URL."""
        if self.redis_password:
            return f"redis://:{self.redis_password}@{self.redis_host}:{self.redis_port}/0"
        return f"redis://{self.redis_host}:{self.redis_port}/0"

    def validate_secrets(self) -> None:
        """Refuse to run outside local environments with placeholder secrets.

        Raises LichConfigError listing every offending field.
        """
        # Fail closed: only an explicit local allowlist skips validation, so an unset,
        # misspelled or unrecognised ENVIRONMENT on a deployed host is still checked.
        if self.environment.strip().lower() in _LOCAL_ENVIRONMENTS:
            return
        names = ["secret_key"]
        if self.auth_strategy == "jwt_builtin":  # keycloak/none projects have no JWT signing key
            names.append("jwt_secret_key")
        offending = []
        for name in names:
            value = getattr(self, name)
            if not value or _is_placeholder(value) or len(value) < _MIN_SECRET_LENGTH:
                offending.append(name)
        if offending:
            raise LichConfigError(
                "Refusing to start in production with placeholder or too-short (<32 chars) secrets: "
                + ", ".join(offending)
                + ". Generate real values, e.g.: python -c \"import secrets; print(secrets.token_urlsafe(48))\""
            )
