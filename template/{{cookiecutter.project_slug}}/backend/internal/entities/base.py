"""Re-export: BaseEntity lives in lich-core. Kept so `from .base import BaseEntity` keeps working
and so `lich make entity` (which checks for this file) still finds it."""
from lich_core.entities import BaseEntity  # noqa: F401
