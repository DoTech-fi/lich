"""
Repository Interfaces (Ports).
These are abstract interfaces that define what the domain needs.
Implementations (adapters) are injected at runtime.
"""
from abc import ABC, abstractmethod
from typing import Generic, List, Optional, TypeVar
from uuid import UUID

from lich_core.entities import BaseEntity

E = TypeVar("E", bound=BaseEntity)


class Repository(ABC, Generic[E]):
    """
    Generic repository interface.

    This is a PORT - it defines WHAT the domain needs,
    not HOW it's implemented. The adapter provides the implementation.
    Domain-specific lookups (get_by_email, ...) belong on domain
    subclasses, e.g. ``class UserRepository(Repository[User])``.
    """

    @abstractmethod
    async def create(self, entity: E) -> E:
        """Create a new entity."""

    @abstractmethod
    async def get_by_id(self, entity_id: UUID) -> Optional[E]:
        """Get entity by ID."""

    @abstractmethod
    async def update(self, entity: E) -> E:
        """Update an existing entity."""

    @abstractmethod
    async def delete(self, entity_id: UUID) -> bool:
        """Delete an entity by ID. Returns True if it existed."""

    @abstractmethod
    async def list_all(self, skip: int = 0, limit: int = 100) -> List[E]:
        """List entities with pagination."""

    @abstractmethod
    async def count(self) -> int:
        """Count total entities."""


class CacheRepository(ABC):
    """Cache repository interface (key-value with TTL)."""

    @abstractmethod
    async def get(self, key: str) -> Optional[str]:
        """Get value by key."""

    @abstractmethod
    async def set(self, key: str, value: str, expire_seconds: Optional[int] = None) -> bool:
        """Set value with optional expiration."""

    @abstractmethod
    async def delete(self, key: str) -> bool:
        """Delete a key."""

    @abstractmethod
    async def exists(self, key: str) -> bool:
        """Check if key exists."""
