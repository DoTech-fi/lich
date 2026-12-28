import inspect
from dataclasses import dataclass
from typing import List, Optional
from uuid import UUID

import pytest

from lich_core.entities import BaseEntity
from lich_core.ports import CacheRepository, Repository


def test_repository_is_abstract():
    with pytest.raises(TypeError):
        Repository()  # type: ignore[abstract]


def test_repository_declares_crud_surface():
    for name in ("create", "get_by_id", "update", "delete", "list_all", "count"):
        method = getattr(Repository, name)
        assert getattr(method, "__isabstractmethod__", False), name
        assert inspect.iscoroutinefunction(method), f"{name} must be async"


@dataclass
class Thing(BaseEntity):
    name: str = ""


class InMemoryThingRepo(Repository[Thing]):
    def __init__(self):
        self._items: dict[UUID, Thing] = {}

    async def create(self, entity: Thing) -> Thing:
        self._items[entity.id] = entity
        return entity

    async def get_by_id(self, entity_id: UUID) -> Optional[Thing]:
        return self._items.get(entity_id)

    async def update(self, entity: Thing) -> Thing:
        self._items[entity.id] = entity
        return entity

    async def delete(self, entity_id: UUID) -> bool:
        return self._items.pop(entity_id, None) is not None

    async def list_all(self, skip: int = 0, limit: int = 100) -> List[Thing]:
        return list(self._items.values())[skip : skip + limit]

    async def count(self) -> int:
        return len(self._items)


async def test_concrete_subclass_works():
    repo = InMemoryThingRepo()
    t = await repo.create(Thing(name="a"))
    assert await repo.get_by_id(t.id) == t
    assert await repo.count() == 1
    assert await repo.delete(t.id) is True


def test_cache_repository_is_abstract():
    with pytest.raises(TypeError):
        CacheRepository()  # type: ignore[abstract]
