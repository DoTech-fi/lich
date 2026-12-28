"""
Settings configuration. Everything generic lives in lich_core.LichSettings;
this subclass only pins project-specific defaults.
"""
from lich_core import LichSettings
from pydantic import Field


class Settings(LichSettings):
    """Application settings loaded from environment."""

    project_name: str = Field(default="{{ cookiecutter.project_slug }}")
    # api/http/__init__.py already carries /v1/... and is mounted once under /api
    api_prefix: str = Field(default="/api")
    auth_strategy: str = Field(default="{{ cookiecutter.auth_strategy }}")
    db_name: str = Field(default="{{ cookiecutter.project_slug }}")
    mongodb_db: str = Field(default="{{ cookiecutter.project_slug }}")
    keycloak_realm: str = Field(default="{{ cookiecutter.project_slug }}")
    keycloak_client_id: str = Field(default="{{ cookiecutter.project_slug }}-web")
    {%- if cookiecutter.use_structured_logging == 'yes' %}
    log_format: str = Field(default="json")
    {%- endif %}


# Global settings instance (imported all over the backend: connection.py, auth.py, redis_cache.py, ...)
settings = Settings()
