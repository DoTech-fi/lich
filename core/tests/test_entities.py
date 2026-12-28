from dataclasses import dataclass
from uuid import UUID

import pytest

from lich_core.entities import BaseEntity


def test_defaults():
    e = BaseEntity()
    assert isinstance(e.id, UUID)
    assert e.created_at.tzinfo is None
    assert e.updated_at is None


def test_touch_sets_updated_at():
    e = BaseEntity()
    e.touch()
    assert e.updated_at is not None
    assert e.updated_at >= e.created_at


def test_subclass_validation_runs_on_init():
    @dataclass
    class Product(BaseEntity):
        price: int = 0

        def _validate(self):
            if self.price < 0:
                raise ValueError("price must be >= 0")

    with pytest.raises(ValueError, match="price must be >= 0"):
        Product(price=-1)
    assert Product(price=5).price == 5
