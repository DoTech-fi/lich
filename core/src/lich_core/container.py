"""Minimal DI container: app-level singletons for repositories and services.

Register once at startup (or via create_app hooks), resolve anywhere:

    container.register(UserRepository, SQLAlchemyUserRepository(session_factory))
    container.register_factory(UserService, lambda: UserService(container.resolve(UserRepository)))
"""
from typing import Any, Callable, Dict, Type, TypeVar

T = TypeVar("T")


class Container:
    def __init__(self):
        self._instances: Dict[Any, Any] = {}
        self._factories: Dict[Any, Callable[[], Any]] = {}

    def register(self, key: Type[T], instance: T) -> None:
        """Register a ready singleton instance."""
        self._instances[key] = instance

    def register_factory(self, key: Type[T], factory: Callable[[], T]) -> None:
        """Register a lazy factory; called once on first resolve, then cached."""
        self._factories[key] = factory

    def resolve(self, key: Type[T]) -> T:
        """Return the singleton for ``key``; build it from the factory if needed."""
        if key in self._instances:
            return self._instances[key]
        if key in self._factories:
            instance = self._factories[key]()
            del self._factories[key]
            self._instances[key] = instance
            return instance
        raise LookupError(f"Nothing registered for {getattr(key, '__name__', key)!r}")

    def __contains__(self, key: Any) -> bool:
        return key in self._instances or key in self._factories
