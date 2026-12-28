"""
Repository Interfaces (Ports).
These are abstract interfaces that define what the domain needs.
Implementations (adapters) are injected at runtime.
"""
from abc import abstractmethod
from typing import Optional

from lich_core.ports import CacheRepository, Repository  # noqa: F401  (CacheRepository re-exported for redis_cache.py)

from internal.entities.user import User


class UserRepository(Repository[User]):
    """User repository port. Generic CRUD (create/get_by_id/update/delete/list_all/count) is inherited."""

    @abstractmethod
    async def get_by_email(self, email: str) -> Optional[User]: ...

    @abstractmethod
    async def get_by_username(self, username: str) -> Optional[User]: ...

    {%- if cookiecutter.auth_strategy == 'keycloak' %}

    @abstractmethod
    async def get_by_keycloak_id(self, keycloak_id: str) -> Optional[User]: ...
    {%- endif %}
