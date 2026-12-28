# Lich v2 Phase 0: lich-core Extraction Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

> **Verified against v1.15.3 on 2026-12-28** (static read only: template `backend/`, `scripts/e2e_local.sh`, `.github/workflows/{e2e,ci}.yml`, `cookiecutter.json`; no `core/` code exists yet and NOTHING in this plan has been executed). Changes made in this refresh, marked inline with **[v1.15.3]**:
> - Tasks 13-14 rewritten against current code (they are no longer RE-VERIFY; their snippets were checked line-by-line against the files as they exist now).
> - Task 1: dependency pins carried over from v1.15.x template repairs (`bcrypt>=4.0.1,<4.1`, `beanie>=1.24.0,<2`, `motor`, `pydantic[email]`).
> - Task 3: BaseEntity keeps NAIVE UTC timestamps (tz-aware would break asyncpg inserts into the template's naive `DateTime` columns).
> - Task 6: the template limiter already has idle-IP eviction (`_sweep_stale`, v1.13+) - core must keep parity, not "invent" it.
> - Task 7: `authSource=admin` in `mongodb_url` (e2e mongo leg depends on it), `auth_strategy` field so the secret guard does not wrongly demand `JWT_SECRET_KEY` on keycloak/none projects, case-insensitive environment check.
> - Task 11: `/ready` endpoint added; router prefix gotcha documented (template router already carries `/v1`).
> - Tasks 1-5, 8, 10, 12 are greenfield and unchanged apart from the notes above; they are still unexecuted drafts and the usual TDD red/green step is the first real verification.

**Goal:** Extract the shared runtime (entities, ports, services base, middleware, config, auth, app factory, DI) from the copy-in cookiecutter template into a versioned `lich-core` pip package, then shrink the template to skeleton + domain code.

**Architecture:** New `core/` directory at repo root with src-layout package `lich_core`, completely independent of the CLI package in `cli/`. Extracted code is de-Jinja'd: cookiecutter conditionals become runtime configuration (optional settings fields, constructor kwargs, pip extras). The template keeps domain code (User entity/service/repo) as example code that imports lich_core bases. v1 copy-in projects are untouched (grandfathered, spec D13).

**Tech Stack:** Python 3.10+, FastAPI, Pydantic v2 + pydantic-settings, pytest + pytest-asyncio, optional extras: SQLAlchemy/asyncpg (postgres), Beanie (mongo), redis, python-jose + passlib + httpx (auth).

---

## File Structure

```
core/                                  # NEW — runtime package, sibling of cli/
|-- pyproject.toml
|-- VERSIONING.md                      # semver + deprecation policy (Task 15)
|-- src/lich_core/
|   |-- __init__.py                    # public API re-exports + __version__
|   |-- py.typed
|   |-- errors.py                      # AppException family (from template pkg/errors)
|   |-- container.py                   # minimal DI container
|   |-- app.py                         # create_app() factory + plugin discovery
|   |-- entities/__init__.py
|   |-- entities/base.py               # BaseEntity
|   |-- ports/__init__.py
|   |-- ports/repository.py            # generic Repository[E] + CacheRepository
|   |-- services/__init__.py
|   |-- services/base.py               # BaseService[E]
|   |-- middleware/__init__.py
|   |-- middleware/rate_limit.py       # FIXED: TTL eviction + optional Redis backend
|   |-- middleware/security_headers.py
|   |-- middleware/csrf.py
|   |-- auth/__init__.py
|   |-- auth/jwt.py                    # token create/decode, settings-explicit
|   +-- auth/keycloak.py               # FIXED: JWKS cache + provisioning callback
|   +-- config.py                      # LichSettings + validate_secrets() guard
|-- tests/                             # mirrors src layout
.github/workflows/publish-core.yml     # NEW — PyPI publish on core-v* tag
template/{{cookiecutter.project_slug}}/backend/   # SHRUNK in Task 13 (+ Dockerfile, Dockerfile.worker, vendor/.gitkeep)
scripts/e2e_local.sh                   # MODIFIED in Task 14 (vendor local wheel)
.github/workflows/ci.yml               # MODIFIED in Task 1 (core test job)
.github/workflows/e2e.yml              # MODIFIED in Task 14 (core/** path trigger)
```

Not extracted (stays copy-in, YAGNI): `timing.py`, `logging.py`, `audit.py`, `sanitize.py` middleware — they are small, cosmetic, and users customize them; extraction adds API surface without fixing any known bug.

## Execution Notes

- Work on branch `v2-phase0-lich-core`.
- Python env: `cd core && pip install -e ".[dev,postgres,redis,auth]"` after Task 1; all `pytest` commands run from `core/`.
- Tasks 1–12 are greenfield (no template changes). Tasks 13–14 were re-verified against v1.15.3 on 2026-12-28 (static read). If the template changes again before execution (anything after commit b5db1f1), re-diff `backend/` first.
- Minimal viable slice (see end of file): Tasks 1,2,3,4,6,7,8,9,10,11,12 + 13,14. Tasks 5 and 15 can follow in a second PR.
- Delete NOTHING from the template until Task 13.

---

## Task 1: Package skeleton + publish workflow

**Files:**
- Create: `core/pyproject.toml`
- Create: `core/src/lich_core/__init__.py`
- Create: `core/src/lich_core/py.typed`
- Create: `core/tests/__init__.py`
- Create: `.github/workflows/publish-core.yml`

- [ ] **Step 1: Write the failing test**

Create `core/tests/test_package.py`:

```python
"""Package metadata smoke tests."""


def test_version_importable():
    import lich_core

    assert lich_core.__version__ == "0.1.0"


def test_public_api_surface():
    import lich_core

    # Filled in by later tasks; the names must exist by end of Phase 0.
    for name in ("__version__",):
        assert hasattr(lich_core, name)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd core && python -m pytest tests/test_package.py -v`
Expected: FAIL (`ModuleNotFoundError: No module named 'lich_core'` or pytest cannot find package)

- [ ] **Step 3: Write the package skeleton**

Create `core/pyproject.toml`:

```toml
[build-system]
requires = ["setuptools>=61.0", "wheel"]
build-backend = "setuptools.build_meta"

[project]
name = "lich-core"
version = "0.1.0"  # D17: lich-core starts 0.1.0, reaches 1.0.0 at v2 GA
description = "Lich runtime library: clean-architecture base classes, middleware, auth, and app factory"
readme = "README.md"
license = { text = "MIT" }
authors = [{ name = "Babak", email = "babak@dotech.fi" }]
requires-python = ">=3.10"
dependencies = [
    "fastapi>=0.110.0",
    "pydantic[email]>=2.5.0",   # [v1.15.3] template DTOs use EmailStr -> email-validator
    "pydantic-settings>=2.1.0",
]

[project.optional-dependencies]
postgres = ["sqlalchemy>=2.0.0", "asyncpg>=0.29.0"]
# [v1.15.3] beanie 2.x breaks init_beanie against current motor (client.append_metadata) - keep <2
mongo = ["motor>=3.3.0", "beanie>=1.24.0,<2"]
redis = ["redis>=5.0.0"]
# [v1.15.3] bcrypt>=4.1 removed bcrypt.__about__, which passlib 1.7.4 reads -> hashing crashes. Keep <4.1.
# python-jose: template floor is 3.3.0; run pip-audit (v1 P4 gate) and raise the floor if it flags CVEs.
auth = ["python-jose[cryptography]>=3.3.0", "passlib[bcrypt]>=1.7.4", "bcrypt>=4.0.1,<4.1", "httpx>=0.26.0"]
dev = ["pytest>=8.0.0", "pytest-asyncio>=0.23.0", "httpx>=0.26.0"]

[tool.setuptools.packages.find]
where = ["src"]

[tool.setuptools.package-data]
lich_core = ["py.typed"]

[tool.pytest.ini_options]
testpaths = ["tests"]
asyncio_mode = "auto"
```

Create `core/src/lich_core/__init__.py`:

```python
"""lich-core — Lich runtime library.

Public API is re-exported here; anything not exported from this module
is private and may change without a deprecation period (see VERSIONING.md).
"""

__version__ = "0.1.0"
```

Create `core/src/lich_core/py.typed` (empty file) and `core/tests/__init__.py` (empty file).

Also create `core/README.md`:

```markdown
# lich-core

Runtime library for projects generated by the [Lich framework](https://github.com/DoTech-fi/lich):
clean-architecture base classes (entities, ports, services), production middleware,
auth adapters, settings with startup secret validation, and the `create_app()` factory.

Installed automatically in projects generated by `lich new` (v2+). v1 copy-in projects
do not depend on this package.
```

- [ ] **Step 4: Install editable and run tests**

Run: `cd core && pip install -e ".[dev]" && python -m pytest tests/test_package.py -v`
Expected: 2 PASSED

- [ ] **Step 5: Create the publish workflow**

Create `.github/workflows/publish-core.yml`:

```yaml
name: Publish lich-core

on:
  push:
    tags:
      - "core-v*"

jobs:
  publish:
    runs-on: ubuntu-latest
    permissions:
      id-token: write  # trusted publishing
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - name: Build
        run: |
          python -m pip install build
          python -m build core/
      - name: Run tests before publish
        run: |
          pip install core/dist/*.whl
          pip install pytest pytest-asyncio httpx
          python -m pytest core/tests -q
      - name: Publish to PyPI
        uses: pypa/gh-action-pypi-publish@release/v1
        with:
          packages-dir: core/dist/
```

- [ ] **Step 6: Add a core test job to ci.yml** **[v1.15.3]**

`ci.yml` today only installs/tests `cli/` (matrix 3.10-3.12). Add a second job so core is gated on every PR (otherwise core is only tested at publish time):

```yaml
  core:
    runs-on: ubuntu-latest
    strategy:
      matrix:
        python-version: ["3.10", "3.11", "3.12"]
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: ${{ matrix.python-version }}
      - name: Test lich-core
        run: |
          python -m pip install --upgrade pip
          cd core
          pip install -e ".[dev,postgres,redis,auth]"
          python -m pytest -q
```

(Add `core/**` to ci.yml `paths` only if ci.yml gains a paths filter; it currently has none.)
Note: the `mongo` extra is deliberately left out of CI-core install until a Beanie-touching test exists; the e2e mongodb leg covers it.

- [ ] **Step 7: Verify workflow syntax and commit**

Run: `python -c "import yaml; [yaml.safe_load(open(f)) for f in ('.github/workflows/publish-core.yml','.github/workflows/ci.yml')]" && echo OK`
Expected: `OK`

```bash
git add core/ .github/workflows/publish-core.yml .github/workflows/ci.yml
git commit -m "feat(core): lich-core package skeleton + publish workflow"
```

---

## Task 2: Extract errors module

**Files:**
- Create: `core/src/lich_core/errors.py`
- Test: `core/tests/test_errors.py`
- Source (read-only): `template/{{cookiecutter.project_slug}}/backend/pkg/errors/exceptions.py`

The source file has no Jinja conditionals — this is a straight extraction plus one addition (`LichConfigError` used by Task 7).

- [ ] **Step 1: Write the failing test**

Create `core/tests/test_errors.py`:

```python
from lich_core.errors import (
    AppException,
    AuthenticationError,
    AuthorizationError,
    ConflictError,
    ExternalServiceError,
    LichConfigError,
    NotFoundError,
    RateLimitError,
    ValidationError,
)


def test_not_found_with_id():
    err = NotFoundError("User", "abc-123")
    assert err.status_code == 404
    assert err.code == "NOT_FOUND"
    assert "abc-123" in err.message


def test_to_dict_shape():
    err = ValidationError("bad input", details={"field": "email"})
    assert err.to_dict() == {
        "error": {"code": "VALIDATION_ERROR", "message": "bad input", "details": {"field": "email"}}
    }


def test_status_codes():
    assert AuthenticationError().status_code == 401
    assert AuthorizationError().status_code == 403
    assert ConflictError().status_code == 409
    assert RateLimitError().status_code == 429
    assert ExternalServiceError().status_code == 503


def test_config_error_is_not_app_exception():
    # Config errors must crash startup, not become a 500 JSON response.
    assert not issubclass(LichConfigError, AppException)
    assert issubclass(LichConfigError, RuntimeError)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd core && python -m pytest tests/test_errors.py -v`
Expected: FAIL (`ModuleNotFoundError: No module named 'lich_core.errors'`)

- [ ] **Step 3: Write the implementation**

Create `core/src/lich_core/errors.py` with the exact content of
`template/{{cookiecutter.project_slug}}/backend/pkg/errors/exceptions.py` (it is pure Python,
copy it verbatim — AppException, NotFoundError, ValidationError, AuthenticationError,
AuthorizationError, ConflictError, RateLimitError, ExternalServiceError), changing only
the module docstring to:

```python
"""
lich-core exception hierarchy.
Following OWASP guidelines - never expose internal details.
"""
```

and appending at the end:

```python
class LichConfigError(RuntimeError):
    """Raised at startup when configuration is invalid (e.g. default secrets in production).

    Deliberately NOT an AppException: it must crash the process during boot,
    never be serialized into an HTTP response.
    """
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd core && python -m pytest tests/test_errors.py -v`
Expected: 4 PASSED

- [ ] **Step 5: Export from package root and commit**

In `core/src/lich_core/__init__.py`, add below `__version__`:

```python
from lich_core.errors import (
    AppException,
    AuthenticationError,
    AuthorizationError,
    ConflictError,
    ExternalServiceError,
    LichConfigError,
    NotFoundError,
    RateLimitError,
    ValidationError,
)
```

Run: `cd core && python -c "from lich_core import NotFoundError; print('OK')"`
Expected: `OK`

```bash
git add core/src/lich_core/errors.py core/src/lich_core/__init__.py core/tests/test_errors.py
git commit -m "feat(core): extract exception hierarchy from template"
```

---

## Task 3: Extract BaseEntity

**Files:**
- Create: `core/src/lich_core/entities/__init__.py`, `core/src/lich_core/entities/base.py`
- Test: `core/tests/test_entities.py`
- Source (read-only): `template/{{cookiecutter.project_slug}}/backend/internal/entities/base.py`

Source has no Jinja. One deliberate fix during extraction: `datetime.utcnow()` is deprecated
in Python 3.12 — replace the call, **but keep the values NAIVE UTC** **[v1.15.3]**. The template's SQLAlchemy
columns are `Column(DateTime)` (no `timezone=True`) and `user_repo.py` copies `entity.created_at` straight into
the model; asyncpg rejects tz-aware datetimes for `timestamp without time zone` (DataError -> register returns
500 and e2e fails). Beanie's `UserDocument` also uses naive `datetime.utcnow`. Making entities tz-aware is a
separate migration (columns + adapters), not part of Phase 0.

- [ ] **Step 1: Write the failing test**

Create `core/tests/test_entities.py`:

```python
from dataclasses import dataclass
from datetime import timezone
from uuid import UUID

import pytest

from lich_core.entities import BaseEntity


def test_defaults():
    e = BaseEntity()
    assert isinstance(e.id, UUID)
    assert e.created_at.tzinfo == timezone.utc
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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd core && python -m pytest tests/test_entities.py -v`
Expected: FAIL (`ModuleNotFoundError: No module named 'lich_core.entities'`)

- [ ] **Step 3: Write the implementation**

Create `core/src/lich_core/entities/base.py`:

```python
"""
Base Entity - Pure domain model.
NO external dependencies (no SQLAlchemy, no Pydantic).
"""
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional
from uuid import UUID, uuid4


def _utcnow() -> datetime:
    """Naive UTC (matches v1 DB columns); not deprecated like datetime.utcnow()."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


@dataclass
class BaseEntity:
    """
    Base class for all domain entities.

    IMPORTANT: This is a PURE domain model.
    - No ORM decorators
    - No Pydantic validators
    - No HTTP-related code

    All business rules and invariants should be enforced here.
    """

    id: UUID = field(default_factory=uuid4)
    created_at: datetime = field(default_factory=_utcnow)
    updated_at: Optional[datetime] = None

    def __post_init__(self):
        """Validate invariants after initialization."""
        self._validate()

    def _validate(self):
        """
        Override in subclasses to enforce domain invariants.
        Raise ValueError for validation failures.
        """

    def touch(self):
        """Update the updated_at timestamp."""
        self.updated_at = _utcnow()
```

Create `core/src/lich_core/entities/__init__.py`:

```python
from lich_core.entities.base import BaseEntity

__all__ = ["BaseEntity"]
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd core && python -m pytest tests/test_entities.py -v`
Expected: 3 PASSED

- [ ] **Step 5: Export and commit**

Add to `core/src/lich_core/__init__.py`:

```python
from lich_core.entities import BaseEntity
```

```bash
git add core/src/lich_core/entities/ core/tests/test_entities.py core/src/lich_core/__init__.py
git commit -m "feat(core): extract BaseEntity (tz-aware timestamps)"
```

---

## Task 4: Repository ports (generic)

**Files:**
- Create: `core/src/lich_core/ports/__init__.py`, `core/src/lich_core/ports/repository.py`
- Test: `core/tests/test_ports.py`
- Source (read-only): `template/{{cookiecutter.project_slug}}/backend/internal/ports/repositories.py`

De-Jinja decision: the template's `UserRepository` is User-specific (get_by_email, get_by_keycloak_id
behind Jinja conditionals). lich-core ships the **generic** `Repository[E]` port with the universal
CRUD surface; domain-specific lookups stay in the template's `UserRepository(Repository[User])`.
`CacheRepository` (template: behind `use_redis` Jinja) becomes unconditional — it is just an
interface; the redis *adapter* is what's optional.

- [ ] **Step 1: Write the failing test**

Create `core/tests/test_ports.py`:

```python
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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd core && python -m pytest tests/test_ports.py -v`
Expected: FAIL (`ModuleNotFoundError: No module named 'lich_core.ports'`)

- [ ] **Step 3: Write the implementation**

Create `core/src/lich_core/ports/repository.py`:

```python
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
```

Create `core/src/lich_core/ports/__init__.py`:

```python
from lich_core.ports.repository import CacheRepository, Repository

__all__ = ["CacheRepository", "Repository"]
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd core && python -m pytest tests/test_ports.py -v`
Expected: 4 PASSED

- [ ] **Step 5: Export and commit**

Add to `core/src/lich_core/__init__.py`:

```python
from lich_core.ports import CacheRepository, Repository
```

```bash
git add core/src/lich_core/ports/ core/tests/test_ports.py core/src/lich_core/__init__.py
git commit -m "feat(core): generic Repository[E] and CacheRepository ports"
```

---

## Task 5: Service base

**Files:**
- Create: `core/src/lich_core/services/__init__.py`, `core/src/lich_core/services/base.py`
- Test: `core/tests/test_services.py`

There is no service base in the template (UserService is standalone) — this codifies its pattern:
service holds a repository port, never knows HTTP or DB details. YAGNI: only the one helper
every template service duplicates (`get existing or raise NotFoundError`).

- [ ] **Step 1: Write the failing test**

Create `core/tests/test_services.py`:

```python
from dataclasses import dataclass
from typing import List, Optional
from uuid import UUID, uuid4

import pytest

from lich_core.entities import BaseEntity
from lich_core.errors import NotFoundError
from lich_core.ports import Repository
from lich_core.services import BaseService


@dataclass
class Widget(BaseEntity):
    name: str = ""


class InMemoryWidgetRepo(Repository[Widget]):
    def __init__(self):
        self._items: dict[UUID, Widget] = {}

    async def create(self, entity: Widget) -> Widget:
        self._items[entity.id] = entity
        return entity

    async def get_by_id(self, entity_id: UUID) -> Optional[Widget]:
        return self._items.get(entity_id)

    async def update(self, entity: Widget) -> Widget:
        self._items[entity.id] = entity
        return entity

    async def delete(self, entity_id: UUID) -> bool:
        return self._items.pop(entity_id, None) is not None

    async def list_all(self, skip: int = 0, limit: int = 100) -> List[Widget]:
        return list(self._items.values())[skip : skip + limit]

    async def count(self) -> int:
        return len(self._items)


class WidgetService(BaseService[Widget]):
    resource_name = "Widget"


async def test_get_or_404_returns_entity():
    repo = InMemoryWidgetRepo()
    w = await repo.create(Widget(name="w1"))
    svc = WidgetService(repo)
    assert await svc.get_or_404(w.id) == w


async def test_get_or_404_raises_not_found_with_resource_name():
    svc = WidgetService(InMemoryWidgetRepo())
    missing = uuid4()
    with pytest.raises(NotFoundError) as exc:
        await svc.get_or_404(missing)
    assert "Widget" in exc.value.message
    assert str(missing) in exc.value.message
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd core && python -m pytest tests/test_services.py -v`
Expected: FAIL (`ModuleNotFoundError: No module named 'lich_core.services'`)

- [ ] **Step 3: Write the implementation**

Create `core/src/lich_core/services/base.py`:

```python
"""
Service base - business logic layer.

Services:
- Contain business logic
- Use ports (interfaces) for external dependencies
- Never know about HTTP or database details
"""
from typing import Generic, TypeVar
from uuid import UUID

from lich_core.entities import BaseEntity
from lich_core.errors import NotFoundError
from lich_core.ports import Repository

E = TypeVar("E", bound=BaseEntity)


class BaseService(Generic[E]):
    """Base class for domain services backed by a single repository."""

    #: Human-readable name used in NotFoundError messages. Override in subclasses.
    resource_name: str = "Resource"

    def __init__(self, repository: Repository[E]):
        self.repository = repository

    async def get_or_404(self, entity_id: UUID) -> E:
        """Return the entity or raise NotFoundError with the resource name."""
        entity = await self.repository.get_by_id(entity_id)
        if entity is None:
            raise NotFoundError(self.resource_name, entity_id)
        return entity
```

Create `core/src/lich_core/services/__init__.py`:

```python
from lich_core.services.base import BaseService

__all__ = ["BaseService"]
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd core && python -m pytest tests/test_services.py -v`
Expected: 2 PASSED

- [ ] **Step 5: Export and commit**

Add to `core/src/lich_core/__init__.py`:

```python
from lich_core.services import BaseService
```

```bash
git add core/src/lich_core/services/ core/tests/test_services.py core/src/lich_core/__init__.py
git commit -m "feat(core): BaseService with get_or_404 helper"
```

---

## Task 6: Middleware — rate limit (fixed), security headers, CSRF

**Files:**
- Create: `core/src/lich_core/middleware/__init__.py`, `rate_limit.py`, `security_headers.py`, `csrf.py`
- Test: `core/tests/test_middleware.py`
- Sources (read-only): `template/.../backend/api/middleware/{rate_limit,security,csrf}.py`

Two changes land during extraction (the whole point of lich-core — spec §3 rationale):
1. **Rate limiter eviction** **[v1.15.3]**: the memory leak was ALREADY fixed in the template during v1 hardening
   (`_sweep_stale` + `_last_sweep`, throttled to once per 60s; unit tests in template `tests/test_rate_limit.py`).
   The core version below must keep behavioral parity (throttled sweep, stale = no timestamps in last 60s) and the
   template test cases must be PORTED into `core/tests/test_middleware.py` (not lost when Task 13 deletes the
   template copy): add `test_sweep_is_throttled` (a stale IP survives a sweep attempted inside the interval).
   New in core: optional Redis backend via constructor kwarg. Known, accepted debt carried over verbatim:
   the first `X-Forwarded-For` hop is client-controlled, so the limiter is bypassable unless a trusted proxy
   overwrites the header - document it in the class docstring, fix post-Phase-0.
2. `security.py` renamed to `security_headers.py` (spec module map).
3. Exempt paths: add `/ready` and `/api/ready` to `EXEMPT_PATHS` (template health router serves both).

- [ ] **Step 1: Write the failing test**

Create `core/tests/test_middleware.py`:

```python
import time

from fastapi import FastAPI
from fastapi.testclient import TestClient

from lich_core.middleware import (
    CSRFMiddleware,
    RateLimitMiddleware,
    SecurityHeadersMiddleware,
)


def make_app(**middleware):
    app = FastAPI()

    @app.get("/ping")
    async def ping():
        return {"ok": True}

    @app.post("/write")
    async def write():
        return {"ok": True}

    for cls, kwargs in middleware.values():
        app.add_middleware(cls, **kwargs)
    return app


def test_security_headers_present():
    app = make_app(sec=(SecurityHeadersMiddleware, {}))
    r = TestClient(app).get("/ping")
    assert r.headers["X-Content-Type-Options"] == "nosniff"
    assert r.headers["X-Frame-Options"] == "DENY"
    assert "Permissions-Policy" in r.headers


def test_rate_limit_429_after_limit():
    app = make_app(rl=(RateLimitMiddleware, {"requests_per_minute": 3}))
    client = TestClient(app)
    for _ in range(3):
        assert client.get("/ping").status_code == 200
    r = client.get("/ping")
    assert r.status_code == 429
    assert r.headers["Retry-After"] == "60"


def test_rate_limit_evicts_idle_ips():
    mw = RateLimitMiddleware(None, requests_per_minute=5, sweep_interval_seconds=0)
    mw.requests["1.2.3.4"] = [time.time() - 120]  # stale entry
    mw.requests["5.6.7.8"] = [time.time()]        # active entry survives
    mw._sweep(now=time.time())
    assert "1.2.3.4" not in mw.requests
    assert "5.6.7.8" in mw.requests


def test_sweep_is_throttled():
    # ported from template tests/test_rate_limit.py (v1.13+): no sweep inside the interval
    mw = RateLimitMiddleware(None, requests_per_minute=5, sweep_interval_seconds=60)
    mw.requests["1.2.3.4"] = [time.time() - 120]
    mw._check_memory("9.9.9.9", time.time())  # triggers sweep only if interval elapsed
    assert "1.2.3.4" in mw.requests


def test_csrf_blocks_unsafe_without_token_and_allows_get():
    app = make_app(csrf=(CSRFMiddleware, {"secret_key": "test-secret"}))
    client = TestClient(app)
    assert client.get("/ping").status_code == 200
    assert client.post("/write").status_code == 403


def test_csrf_roundtrip():
    mw = CSRFMiddleware(None, secret_key="test-secret")
    token = mw._generate_token()
    assert mw._validate_token(token) is True
    assert mw._validate_token(token + "tampered") is False
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd core && python -m pytest tests/test_middleware.py -v`
Expected: FAIL (`ModuleNotFoundError: No module named 'lich_core.middleware'`)

- [ ] **Step 3: Write security_headers.py and csrf.py**

Create `core/src/lich_core/middleware/security_headers.py` with the exact content of the template's
`api/middleware/security.py` (no Jinja in source; copy verbatim, update module docstring header to
`lich-core Security Headers Middleware` and the enable-hint import path to
`from lich_core.middleware import SecurityHeadersMiddleware`).

Create `core/src/lich_core/middleware/csrf.py` with the exact content of the template's
`api/middleware/csrf.py` (copy verbatim including `get_csrf_router`, update docstring import hint to
`from lich_core.middleware import CSRFMiddleware`).

- [ ] **Step 4: Write the fixed rate_limit.py**

Create `core/src/lich_core/middleware/rate_limit.py`:

```python
"""
Rate Limit Middleware - Prevent API abuse.

In-memory fixed-window limiter with idle-IP eviction (default), or Redis-backed
fixed window when ``redis_url`` is provided (multi-worker safe).

Usage:
    app.add_middleware(RateLimitMiddleware, requests_per_minute=60)
    app.add_middleware(RateLimitMiddleware, requests_per_minute=60, redis_url="redis://redis:6379/0")
"""
import time
from typing import Callable, Dict, List, Optional

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

EXEMPT_PATHS = ("/health", "/api/health", "/ready", "/api/ready")


def client_ip_from(request: Request) -> str:
    """Original client IP, honoring X-Forwarded-For behind Traefik/Nginx."""
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


class RateLimitMiddleware(BaseHTTPMiddleware):
    def __init__(
        self,
        app,
        requests_per_minute: int = 60,
        redis_url: Optional[str] = None,
        sweep_interval_seconds: int = 60,
    ):
        super().__init__(app)
        self.requests_per_minute = requests_per_minute
        self.requests: Dict[str, List[float]] = {}
        self._redis = None
        self._redis_url = redis_url
        self._sweep_interval = sweep_interval_seconds
        self._last_sweep = time.time()

    def _sweep(self, now: float) -> None:
        """Evict IPs with no requests in the last window (fixes unbounded growth)."""
        minute_ago = now - 60
        stale = [ip for ip, stamps in self.requests.items() if not stamps or stamps[-1] <= minute_ago]
        for ip in stale:
            del self.requests[ip]
        self._last_sweep = now

    async def _check_redis(self, client_ip: str) -> Optional[int]:
        """Fixed-window count via Redis INCR+EXPIRE. Returns remaining, or None if over limit."""
        if self._redis is None:
            import redis.asyncio as aioredis  # requires lich-core[redis]

            self._redis = aioredis.from_url(self._redis_url)
        window = int(time.time() // 60)
        key = f"lich:ratelimit:{client_ip}:{window}"
        count = await self._redis.incr(key)
        if count == 1:
            await self._redis.expire(key, 90)
        if count > self.requests_per_minute:
            return None
        return self.requests_per_minute - count

    def _check_memory(self, client_ip: str, now: float) -> Optional[int]:
        if now - self._last_sweep >= self._sweep_interval:
            self._sweep(now)
        minute_ago = now - 60
        stamps = [t for t in self.requests.get(client_ip, []) if t > minute_ago]
        if len(stamps) >= self.requests_per_minute:
            self.requests[client_ip] = stamps
            return None
        stamps.append(now)
        self.requests[client_ip] = stamps
        return self.requests_per_minute - len(stamps)

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        if request.url.path in EXEMPT_PATHS:
            return await call_next(request)

        client_ip = client_ip_from(request)
        if self._redis_url:
            remaining = await self._check_redis(client_ip)
        else:
            remaining = self._check_memory(client_ip, time.time())

        if remaining is None:
            return JSONResponse(
                status_code=429,
                content={"detail": "Too many requests", "retry_after": 60},
                headers={"Retry-After": "60"},
            )

        response = await call_next(request)
        response.headers["X-RateLimit-Limit"] = str(self.requests_per_minute)
        response.headers["X-RateLimit-Remaining"] = str(remaining)
        return response
```

Create `core/src/lich_core/middleware/__init__.py`:

```python
from lich_core.middleware.csrf import CSRFMiddleware, get_csrf_router
from lich_core.middleware.rate_limit import RateLimitMiddleware
from lich_core.middleware.security_headers import SecurityHeadersMiddleware

__all__ = [
    "CSRFMiddleware",
    "RateLimitMiddleware",
    "SecurityHeadersMiddleware",
    "get_csrf_router",
]
```

- [ ] **Step 5: Run tests to verify they pass**

Run: `cd core && python -m pytest tests/test_middleware.py -v`
Expected: 5 PASSED (Redis path is exercised only in e2e; unit tests cover memory backend)

- [ ] **Step 6: Commit**

```bash
git add core/src/lich_core/middleware/ core/tests/test_middleware.py
git commit -m "feat(core): middleware extraction — rate limiter gains idle-IP eviction + optional Redis backend"
```

---

## Task 7: Settings + startup secret guard

**Files:**
- Create: `core/src/lich_core/config.py`
- Test: `core/tests/test_config.py`
- Source (read-only): `template/.../backend/pkg/config/settings.py`

**[v1.15.3] Template behavior that core MUST preserve (all verified in current `pkg/config/settings.py`):**
- `mongodb_url` ends with `?authSource=admin` (root user lives in the admin DB; without it the e2e mongodb leg cannot authenticate).
- Guard compares `environment.lower() == "production"` (not case-sensitive) and checks only secrets that exist for the chosen auth strategy.
- Env var names are the field names (`DB_HOST`, `DB_USER`, `DB_PASSWORD`, `DB_NAME`, `MONGODB_HOST`, `MONGODB_USER`, `MONGODB_PASSWORD`, `MONGODB_DB`, `REDIS_HOST`, `JWT_SECRET_KEY`, `SECRET_KEY`, `ENVIRONMENT`) - `scripts/e2e_local.sh` sets exactly these; do not rename any field.
- Behavior change to accept knowingly: v1 raises at `Settings()` construction (import time); core raises at app startup via `validate_secrets()`. The template test `tests/test_settings_guard.py` is therefore rewritten in Task 13 Step 3.

De-Jinja decision: every conditional block (postgres/mongo/redis/keycloak/jwt) becomes an
always-present optional group with the same field names and defaults; projects use what they need.
The `"change-me"` guard (spec §Phase 1 of v1 hardening + D15) is built in: `validate_secrets()`
raises `LichConfigError` in production. `create_app()` calls it (Task 9).

- [ ] **Step 1: Write the failing test**

Create `core/tests/test_config.py`:

```python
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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd core && python -m pytest tests/test_config.py -v`
Expected: FAIL (`ModuleNotFoundError`)

- [ ] **Step 3: Write the implementation**

Create `core/src/lich_core/config.py`:

```python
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
        """Refuse to run production with placeholder secrets.

        Raises LichConfigError listing every offending field.
        """
        if self.environment.lower() != "production":
            return
        names = ["secret_key"]
        if self.auth_strategy == "jwt_builtin":  # keycloak/none projects have no JWT signing key
            names.append("jwt_secret_key")
        offending = [
            name
            for name in names
            if _PLACEHOLDER in getattr(self, name).lower() or not getattr(self, name)
        ]
        if offending:
            raise LichConfigError(
                "Refusing to start in production with placeholder secrets: "
                + ", ".join(offending)
                + ". Generate real values, e.g.: python -c \"import secrets; print(secrets.token_urlsafe(48))\""
            )
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd core && python -m pytest tests/test_config.py -v`
Expected: 7 PASSED

- [ ] **Step 5: Export and commit**

Add to `core/src/lich_core/__init__.py`:

```python
from lich_core.config import LichSettings
```

```bash
git add core/src/lich_core/config.py core/tests/test_config.py core/src/lich_core/__init__.py
git commit -m "feat(core): LichSettings with built-in production secret guard"
```

---

## Task 8: Auth — JWT

**Files:**
- Create: `core/src/lich_core/auth/__init__.py`, `core/src/lich_core/auth/jwt.py`
- Test: `core/tests/test_auth_jwt.py`
- Source (read-only): `template/.../backend/internal/services/auth_deps.py` (jwt_builtin branch)

De-Jinja + decoupling: the template's `create_access_token`/`create_refresh_token` read a global
`settings` — extracted versions take the settings object explicitly (no global state in a library).
A `decode_token` helper (the template inlines this in `get_current_user`) raises lich-core
`AuthenticationError` so apps get consistent 401s.

- [ ] **Step 1: Write the failing test**

Create `core/tests/test_auth_jwt.py`:

```python
import pytest

from lich_core.auth import create_access_token, create_refresh_token, decode_token
from lich_core.config import LichSettings
from lich_core.errors import AuthenticationError

SETTINGS = LichSettings(jwt_secret_key="unit-test-secret")


def test_access_token_roundtrip():
    token = create_access_token({"sub": "user-1"}, SETTINGS)
    payload = decode_token(token, SETTINGS, expected_type="access")
    assert payload["sub"] == "user-1"
    assert payload["type"] == "access"
    assert "exp" in payload


def test_refresh_token_roundtrip():
    token = create_refresh_token({"sub": "user-1"}, SETTINGS)
    payload = decode_token(token, SETTINGS, expected_type="refresh")
    assert payload["type"] == "refresh"


def test_wrong_type_rejected():
    token = create_refresh_token({"sub": "user-1"}, SETTINGS)
    with pytest.raises(AuthenticationError):
        decode_token(token, SETTINGS, expected_type="access")


def test_tampered_token_rejected():
    token = create_access_token({"sub": "user-1"}, SETTINGS)
    with pytest.raises(AuthenticationError):
        decode_token(token + "x", SETTINGS, expected_type="access")


def test_wrong_secret_rejected():
    token = create_access_token({"sub": "user-1"}, SETTINGS)
    other = LichSettings(jwt_secret_key="different-secret")
    with pytest.raises(AuthenticationError):
        decode_token(token, other, expected_type="access")
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd core && python -m pytest tests/test_auth_jwt.py -v`
Expected: FAIL (`ModuleNotFoundError: No module named 'lich_core.auth'`)

- [ ] **Step 3: Write the implementation**

Create `core/src/lich_core/auth/jwt.py`:

```python
"""JWT helpers (access/refresh). Requires lich-core[auth]."""
from datetime import datetime, timedelta, timezone
from typing import Optional

from jose import JWTError, jwt

from lich_core.config import LichSettings
from lich_core.errors import AuthenticationError


def create_access_token(
    data: dict, settings: LichSettings, expires_delta: Optional[timedelta] = None
) -> str:
    """Create JWT access token."""
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + (
        expires_delta or timedelta(minutes=settings.jwt_access_token_expire_minutes)
    )
    to_encode.update({"exp": expire, "type": "access"})
    return jwt.encode(to_encode, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def create_refresh_token(data: dict, settings: LichSettings) -> str:
    """Create JWT refresh token."""
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + timedelta(days=settings.jwt_refresh_token_expire_days)
    to_encode.update({"exp": expire, "type": "refresh"})
    return jwt.encode(to_encode, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def decode_token(token: str, settings: LichSettings, expected_type: str = "access") -> dict:
    """Decode and validate a token; raises AuthenticationError on any failure."""
    try:
        payload = jwt.decode(token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm])
    except JWTError as exc:
        raise AuthenticationError("Invalid token") from exc
    if payload.get("type") != expected_type:
        raise AuthenticationError("Invalid token type")
    return payload
```

Create `core/src/lich_core/auth/__init__.py`:

```python
from lich_core.auth.jwt import create_access_token, create_refresh_token, decode_token

__all__ = ["create_access_token", "create_refresh_token", "decode_token"]
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd core && pip install -e ".[dev,auth]" && python -m pytest tests/test_auth_jwt.py -v`
Expected: 5 PASSED

- [ ] **Step 5: Commit**

```bash
git add core/src/lich_core/auth/ core/tests/test_auth_jwt.py
git commit -m "feat(core): JWT helpers — settings-explicit, typed 401 errors"
```

---

## Task 9: Auth — Keycloak (JWKS cache + external-user callback)

**Files:**
- Create: `core/src/lich_core/auth/keycloak.py`
- Modify: `core/src/lich_core/auth/__init__.py`
- Test: `core/tests/test_auth_keycloak.py`
- Source (read-only): `template/.../backend/internal/services/auth_deps.py` (keycloak branch)

Two template bugs fixed at the design level:
1. **JWKS fetched on every request** → `KeycloakVerifier` caches JWKS with a TTL.
2. **Auto-created users crash** (CreateUserRequest without password) → lich-core does NOT create
   users. `verify()` returns claims; the app registers its own provisioning logic. The template's
   provisioning path is rewritten in Task 13 with a dedicated external-user method.

- [ ] **Step 1: Write the failing test**

Create `core/tests/test_auth_keycloak.py`:

```python
import time
from unittest.mock import AsyncMock, patch

import pytest

from lich_core.auth import KeycloakVerifier
from lich_core.errors import AuthenticationError, ExternalServiceError

JWKS = {"keys": [{"kty": "RSA", "kid": "k1", "n": "abc", "e": "AQAB"}]}


def make_verifier(**kwargs):
    return KeycloakVerifier(
        url="http://keycloak:8080", realm="test", client_id="test-web", **kwargs
    )


async def test_jwks_is_cached():
    v = make_verifier(jwks_ttl_seconds=3600)
    with patch.object(v, "_fetch_jwks", new=AsyncMock(return_value=JWKS)) as fetch:
        await v._get_jwks()
        await v._get_jwks()
    assert fetch.await_count == 1


async def test_jwks_refetched_after_ttl():
    v = make_verifier(jwks_ttl_seconds=0)
    with patch.object(v, "_fetch_jwks", new=AsyncMock(return_value=JWKS)) as fetch:
        await v._get_jwks()
        time.sleep(0.01)
        await v._get_jwks()
    assert fetch.await_count == 2


async def test_invalid_token_raises_authentication_error():
    v = make_verifier()
    with patch.object(v, "_fetch_jwks", new=AsyncMock(return_value=JWKS)):
        with pytest.raises(AuthenticationError):
            await v.verify("not-a-jwt")


async def test_unreachable_keycloak_raises_external_service_error():
    v = make_verifier()
    with patch.object(v, "_fetch_jwks", new=AsyncMock(side_effect=ExternalServiceError("Keycloak"))):
        with pytest.raises(ExternalServiceError):
            await v.verify("whatever")
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd core && python -m pytest tests/test_auth_keycloak.py -v`
Expected: FAIL (`ImportError: cannot import name 'KeycloakVerifier'`)

- [ ] **Step 3: Write the implementation**

Create `core/src/lich_core/auth/keycloak.py`:

```python
"""Keycloak token verification with cached JWKS. Requires lich-core[auth].

lich-core verifies tokens and returns claims. User provisioning (get-or-create)
is application logic — register it app-side, e.g.:

    verifier = KeycloakVerifier(url=..., realm=..., client_id=...)

    async def current_user(creds = Depends(security), svc = Depends(get_user_service)):
        claims = await verifier.verify(creds.credentials)
        # [v1.15.3] the template already ships UserService.create_external_user(email, username, first_name,
        # last_name, keycloak_id): no password, is_verified=True (the IdP verified the email). Reuse it.
        return await provision_from_claims(svc, claims)
"""
import time
from typing import Optional

from jose import JWTError, jwt

from lich_core.errors import AuthenticationError, ExternalServiceError


class KeycloakVerifier:
    """Verifies Keycloak RS256 tokens; caches the realm JWKS with a TTL."""

    def __init__(self, url: str, realm: str, client_id: str, jwks_ttl_seconds: int = 3600):
        self.url = url.rstrip("/")
        self.realm = realm
        self.client_id = client_id
        self.jwks_ttl_seconds = jwks_ttl_seconds
        self._jwks: Optional[dict] = None
        self._jwks_fetched_at: float = 0.0

    @property
    def jwks_url(self) -> str:
        return f"{self.url}/realms/{self.realm}/protocol/openid-connect/certs"

    async def _fetch_jwks(self) -> dict:
        import httpx

        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                response = await client.get(self.jwks_url)
                response.raise_for_status()
                return response.json()
        except httpx.HTTPError as exc:
            raise ExternalServiceError("Keycloak", "JWKS endpoint unreachable") from exc

    async def _get_jwks(self) -> dict:
        now = time.time()
        if self._jwks is None or now - self._jwks_fetched_at >= self.jwks_ttl_seconds:
            self._jwks = await self._fetch_jwks()
            self._jwks_fetched_at = now
        return self._jwks

    async def verify(self, token: str) -> dict:
        """Verify signature/audience and return the claims dict.

        Raises AuthenticationError (bad token) or ExternalServiceError (Keycloak down).
        """
        jwks = await self._get_jwks()
        try:
            return jwt.decode(token, jwks, algorithms=["RS256"], audience=self.client_id)
        except JWTError as exc:
            raise AuthenticationError("Invalid token") from exc
```

Update `core/src/lich_core/auth/__init__.py`:

```python
from lich_core.auth.jwt import create_access_token, create_refresh_token, decode_token
from lich_core.auth.keycloak import KeycloakVerifier

__all__ = ["KeycloakVerifier", "create_access_token", "create_refresh_token", "decode_token"]
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd core && python -m pytest tests/test_auth_keycloak.py -v`
Expected: 4 PASSED

- [ ] **Step 5: Commit**

```bash
git add core/src/lich_core/auth/ core/tests/test_auth_keycloak.py
git commit -m "feat(core): KeycloakVerifier with TTL-cached JWKS; provisioning stays app-side"
```

---

## Task 10: DI container

**Files:**
- Create: `core/src/lich_core/container.py`
- Test: `core/tests/test_container.py`

Fixes the "new repo per request" pattern (review finding): app-level singletons registered once,
resolved everywhere. No external library (YAGNI) — dict-based, type-keyed.

- [ ] **Step 1: Write the failing test**

Create `core/tests/test_container.py`:

```python
import pytest

from lich_core.container import Container


class Repo:
    pass


class Service:
    def __init__(self, repo: Repo):
        self.repo = repo


def test_register_and_resolve_singleton():
    c = Container()
    repo = Repo()
    c.register(Repo, repo)
    assert c.resolve(Repo) is repo
    assert c.resolve(Repo) is repo  # same instance every time


def test_register_factory_is_lazy_and_cached():
    c = Container()
    calls = []
    c.register_factory(Repo, lambda: (calls.append(1), Repo())[1])
    assert calls == []
    first = c.resolve(Repo)
    second = c.resolve(Repo)
    assert first is second
    assert calls == [1]


def test_factory_can_depend_on_container():
    c = Container()
    c.register(Repo, Repo())
    c.register_factory(Service, lambda: Service(c.resolve(Repo)))
    assert c.resolve(Service).repo is c.resolve(Repo)


def test_resolve_unregistered_raises_lookup_error():
    with pytest.raises(LookupError, match="Repo"):
        Container().resolve(Repo)


def test_contains():
    c = Container()
    assert Repo not in c
    c.register(Repo, Repo())
    assert Repo in c
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd core && python -m pytest tests/test_container.py -v`
Expected: FAIL (`ModuleNotFoundError: No module named 'lich_core.container'`)

- [ ] **Step 3: Write the implementation**

Create `core/src/lich_core/container.py`:

```python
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
            instance = self._factories.pop(key)()
            self._instances[key] = instance
            return instance
        raise LookupError(f"Nothing registered for {getattr(key, '__name__', key)!r}")

    def __contains__(self, key: Any) -> bool:
        return key in self._instances or key in self._factories
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd core && python -m pytest tests/test_container.py -v`
Expected: 5 PASSED

- [ ] **Step 5: Export and commit**

Add to `core/src/lich_core/__init__.py`:

```python
from lich_core.container import Container
```

```bash
git add core/src/lich_core/container.py core/tests/test_container.py core/src/lich_core/__init__.py
git commit -m "feat(core): minimal type-keyed DI container"
```

---

## Task 11: create_app() factory

**Files:**
- Create: `core/src/lich_core/app.py`
- Test: `core/tests/test_app.py`
- Source (read-only): `template/.../backend/main.py`

**[v1.15.3] Prefix gotcha:** `routers` are mounted at `settings.api_prefix` (default `/api/v1`). The template's
`api/http/__init__.py` router ALREADY carries `/v1/auth`, `/v1/users` and `main.py` mounts it at `/api`. So the
template's `Settings` subclass MUST set `api_prefix = "/api"`; otherwise routes become `/api/v1/v1/auth/...` and
the e2e register/login step 404s. (Do not change the frozen C5 `create_app` signature to fix this.) Add a test:
`create_app(LichSettings(api_prefix="/api"), routers=[router_with_v1_prefix])` serves `/api/v1/things`.

Inversion of control: today the template's `main.py` wires everything by hand (middleware all
commented out — review finding "security disabled by default"). `create_app()` wires CORS +
security headers + rate limit by default, validates secrets, runs startup/shutdown hooks with the
container, registers health endpoints and the AppException→JSON handler.

- [ ] **Step 1: Write the failing test**

Create `core/tests/test_app.py`:

```python
from fastapi import APIRouter
from fastapi.testclient import TestClient

import pytest

from lich_core import Container, LichSettings
from lich_core.app import create_app
from lich_core.errors import LichConfigError, NotFoundError


def test_health_endpoints():
    app = create_app(LichSettings(), discover_plugins=False)
    client = TestClient(app)
    assert client.get("/health").json()["status"] == "healthy"
    assert client.get("/api/health").json()["status"] == "healthy"


def test_routers_mounted_under_prefix():
    router = APIRouter()

    @router.get("/things")
    async def things():
        return []

    app = create_app(LichSettings(), routers=[router], discover_plugins=False)
    assert TestClient(app).get("/api/v1/things").status_code == 200


def test_app_exception_becomes_json():
    router = APIRouter()

    @router.get("/boom")
    async def boom():
        raise NotFoundError("Widget", "w-1")

    app = create_app(LichSettings(), routers=[router], discover_plugins=False)
    r = TestClient(app).get("/api/v1/boom")
    assert r.status_code == 404
    assert r.json()["error"]["code"] == "NOT_FOUND"


def test_security_headers_on_by_default():
    app = create_app(LichSettings(), discover_plugins=False)
    r = TestClient(app).get("/health")
    assert r.headers["X-Content-Type-Options"] == "nosniff"


def test_production_with_default_secrets_refuses_to_boot():
    app = create_app(LichSettings(environment="production"), discover_plugins=False)
    with pytest.raises(LichConfigError):
        with TestClient(app):  # enters lifespan
            pass


def test_startup_hook_receives_container():
    seen = {}

    async def hook(container: Container):
        seen["container"] = container

    app = create_app(LichSettings(), on_startup=[hook], discover_plugins=False)
    with TestClient(app):
        pass
    assert isinstance(seen["container"], Container)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd core && python -m pytest tests/test_app.py -v`
Expected: FAIL (`ModuleNotFoundError: No module named 'lich_core.app'`)

- [ ] **Step 3: Write the implementation**

Create `core/src/lich_core/app.py`:

```python
"""create_app() — the lich-core application factory (inversion of control).

    from lich_core import create_app, LichSettings

    app = create_app(LichSettings(), routers=[users_router], on_startup=[init_db])
"""
from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import Awaitable, Callable, Optional, Sequence

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from starlette.responses import JSONResponse

from lich_core.config import LichSettings
from lich_core.container import Container
from lich_core.errors import AppException
from lich_core.middleware import RateLimitMiddleware, SecurityHeadersMiddleware

StartupHook = Callable[[Container], Awaitable[None]]


@dataclass
class MiddlewareConfig:
    """Which built-in middleware create_app wires. Secure defaults."""

    security_headers: bool = True
    rate_limit_per_minute: Optional[int] = 60
    rate_limit_redis_url: Optional[str] = None


def create_app(
    settings: Optional[LichSettings] = None,
    *,
    routers: Sequence = (),
    container: Optional[Container] = None,
    on_startup: Sequence[StartupHook] = (),
    on_shutdown: Sequence[StartupHook] = (),
    middleware: Optional[MiddlewareConfig] = None,
    discover_plugins: bool = True,
    title: Optional[str] = None,
) -> FastAPI:
    settings = settings or LichSettings()
    container = container or Container()
    middleware = middleware or MiddlewareConfig()
    container.register(LichSettings, settings)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        settings.validate_secrets()  # crash-at-boot guard, never in a request
        for hook in on_startup:
            await hook(container)
        yield
        for hook in on_shutdown:
            await hook(container)

    app = FastAPI(
        title=title or f"{settings.project_name} API",
        docs_url="/api/docs",
        redoc_url="/api/redoc",
        openapi_url="/api/openapi.json",
        lifespan=lifespan,
    )
    app.state.container = container
    app.state.settings = settings

    # Middleware — order matters: added last runs first.
    if middleware.rate_limit_per_minute:
        app.add_middleware(
            RateLimitMiddleware,
            requests_per_minute=middleware.rate_limit_per_minute,
            redis_url=middleware.rate_limit_redis_url,
        )
    if middleware.security_headers:
        app.add_middleware(SecurityHeadersMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(AppException)
    async def app_exception_handler(request: Request, exc: AppException):
        return JSONResponse(status_code=exc.status_code, content=exc.to_dict())

    @app.get("/health")
    @app.get("/api/health")
    async def health_check():
        return {"status": "healthy", "service": settings.project_name}

    # [v1.15.3] template main.py serves /ready and tests/test_api_integration.py asserts it
    @app.get("/ready")
    @app.get("/api/ready")
    async def readiness_check():
        return {"status": "ready", "service": settings.project_name}

    for router in routers:
        app.include_router(router, prefix=settings.api_prefix)

    if discover_plugins:
        from lich_core.plugins import load_plugins

        load_plugins(app, container)

    return app
```

Note: `lich_core.plugins` does not exist yet — Task 12 creates it. For this task's tests every
call passes `discover_plugins=False`, so the import never executes.

- [ ] **Step 4: Run test to verify it passes**

Run: `cd core && python -m pytest tests/test_app.py -v`
Expected: 6 PASSED (7 with the `/ready` + custom-prefix tests you add)

- [ ] **Step 5: Export and commit**

Add to `core/src/lich_core/__init__.py`:

```python
from lich_core.app import MiddlewareConfig, create_app
```

```bash
git add core/src/lich_core/app.py core/tests/test_app.py core/src/lich_core/__init__.py
git commit -m "feat(core): create_app factory — secure middleware defaults, boot-time secret guard, DI wiring"
```

---

## Task 12: Plugin discovery (lich.plugins entry points)

**Files:**
- Create: `core/src/lich_core/plugins.py`
- Test: `core/tests/test_plugins.py`

Consumes the same `lich.plugins` entry-points group as Feature 7 (spec §11): runtime plugin parts
(middleware, startup hooks) register through lich-core; scaffold parts stay copy-in.

- [ ] **Step 1: Write the failing test**

Create `core/tests/test_plugins.py`:

```python
from unittest.mock import MagicMock, patch

from fastapi import FastAPI

from lich_core.container import Container
from lich_core.plugins import load_plugins


def _entry_point(plugin) -> MagicMock:
    ep = MagicMock()
    ep.name = "demo"
    ep.load.return_value = plugin
    return ep


def test_plugins_register_with_app_and_container():
    class Plugin:
        def __init__(self):
            self.seen = None

        def register(self, app, container):
            self.seen = (app, container)

    plugin = Plugin()
    app, container = FastAPI(), Container()
    with patch("lich_core.plugins.entry_points", return_value=[_entry_point(plugin)]):
        loaded = load_plugins(app, container)
    assert loaded == ["demo"]
    assert plugin.seen == (app, container)


def test_plugin_without_register_is_skipped_not_fatal():
    app, container = FastAPI(), Container()
    with patch("lich_core.plugins.entry_points", return_value=[_entry_point(object())]):
        assert load_plugins(app, container) == []


def test_no_plugins_installed():
    with patch("lich_core.plugins.entry_points", return_value=[]):
        assert load_plugins(FastAPI(), Container()) == []
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd core && python -m pytest tests/test_plugins.py -v`
Expected: FAIL (`ModuleNotFoundError: No module named 'lich_core.plugins'`)

- [ ] **Step 3: Write the implementation**

Create `core/src/lich_core/plugins.py`:

```python
"""Runtime plugin discovery via the ``lich.plugins`` entry-points group.

A plugin exposes an object with ``register(app, container)``:

    # plugin pyproject.toml
    [project.entry-points."lich.plugins"]
    my_plugin = "my_plugin:plugin"
"""
import logging
from importlib.metadata import entry_points
from typing import List

from fastapi import FastAPI

from lich_core.container import Container

logger = logging.getLogger("lich_core.plugins")

GROUP = "lich.plugins"


def load_plugins(app: FastAPI, container: Container) -> List[str]:
    """Load every installed lich plugin. Returns names of successfully registered plugins.

    A broken plugin is logged and skipped — one bad install must not brick the app.
    """
    loaded: List[str] = []
    for ep in entry_points(group=GROUP):
        try:
            plugin = ep.load()
            register = getattr(plugin, "register", None)
            if register is None:
                logger.warning("lich plugin %r has no register(app, container); skipped", ep.name)
                continue
            register(app, container)
            loaded.append(ep.name)
        except Exception:
            logger.exception("lich plugin %r failed to load; skipped", ep.name)
    return loaded
```

- [ ] **Step 4: Run tests to verify they pass (including full suite)**

Run: `cd core && python -m pytest -q`
Expected: all tests pass (48 tests across Tasks 1-12), no errors, exit code 0

- [ ] **Step 5: Commit**

```bash
git add core/src/lich_core/plugins.py core/tests/test_plugins.py
git commit -m "feat(core): lich.plugins entry-point discovery in create_app"
```

---

## Task 13: Template shrink **[VERIFIED against v1.15.3, 2026-12-28 - static read, not yet executed]**

**Files (all paths under `template/{{cookiecutter.project_slug}}/backend/`; each was read on 2026-12-28):**
- Modify: `requirements.txt`, `main.py`, `pkg/config/settings.py`, `Dockerfile`, `Dockerfile.worker`
- Modify (become thin shims, NOT deleted): `internal/entities/base.py`, `pkg/errors/exceptions.py`
- Modify: `internal/ports/repositories.py`, `internal/services/auth_deps.py`, `api/middleware/__init__.py` (docstring only)
- Modify tests: `tests/test_settings_guard.py` (rewrite), `tests/test_rate_limit.py` (delete - ported to core in Task 6)
- Create: `internal/bootstrap.py`, `vendor/.gitkeep`
- Delete: `api/middleware/rate_limit.py`, `api/middleware/security.py`, `api/middleware/csrf.py`
- Keep untouched: `internal/services/user_service.py` (see Step 5), `api/http/auth.py`, `api/http/users.py`, `internal/services/__init__.py`, `internal/adapters/**`, `internal/adapters/cache/redis_cache.py`

Design rule for this task: **smallest diff that makes `lich_core` the runtime source of truth.** Where an import path is used in several places (`pkg.errors.exceptions`, `internal.entities.base`, `auth_deps.create_access_token`), keep the module as a one-line re-export so callers and the existing tests do not change. `grep` on 2026-12-28 found these consumers: `tests/test_user_service.py` and `internal/services/user_service.py` import `pkg.errors.exceptions`; `api/http/auth.py` and `internal/services/__init__.py` import `create_access_token`/`create_refresh_token` from `auth_deps`; `internal/adapters/cache/redis_cache.py` imports `CacheRepository` from `internal.ports.repositories`; `internal/entities/user.py` does `from .base import BaseEntity`.

- [ ] **Step 1: requirements.txt** - add lich-core, keep every existing pin (they are the v1.15.x repairs; do NOT drop them just because core also declares them - the template pins are what the e2e image resolves against)

Insert after the `# Core` header block in `requirements.txt`:

```
# lich-core runtime (middleware, settings, auth helpers, app factory)
lich-core[{% if cookiecutter.database == 'postgresql' %}postgres{% else %}mongo{% endif %}{% if cookiecutter.use_redis == 'yes' %},redis{% endif %}{% if cookiecutter.auth_strategy in ('jwt_builtin', 'keycloak') %},auth{% endif %}]>=0.1.0
```

Leave `bcrypt>=4.0.1,<4.1`, `beanie>=1.24.0,<2`, `pydantic[email]`, `passlib[bcrypt]`, `python-jose[cryptography]`, `python-keycloak` lines exactly as they are. (`auth_strategy` also has an `auth_proxy` value in `cookiecutter.json`; it gets no `auth` extra, same as `none`. Note: the template currently defines no `get_current_user` for `auth_proxy` at all - pre-existing bug, out of scope, tracked separately.)

- [ ] **Step 2: Dockerfiles - make a locally built wheel installable before lich-core is on PyPI**

Both Dockerfiles run `pip install -r requirements.txt` against a build context that only has `requirements.txt` copied at that point, so a vendored wheel would be invisible (the original Task 14 sed-into-requirements idea fails here). Fix once, permanently:

`Dockerfile` (builder stage), replace the "Install dependencies" block with:

```dockerfile
# Install dependencies (vendor/ holds a locally built lich-core wheel during pre-PyPI development / e2e;
# it is empty in normal projects and pip simply falls through to PyPI)
COPY requirements.txt .
COPY vendor/ ./vendor/
ENV PIP_FIND_LINKS=/app/vendor
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt
```

`Dockerfile.worker`: same two additions (`COPY vendor/ ./vendor/` and `ENV PIP_FIND_LINKS=/app/vendor`) before its `RUN pip install`.

Create an empty `backend/vendor/.gitkeep` so `COPY vendor/` never fails. (`ENV PIP_FIND_LINKS` is a builder-stage setting only; the runtime stage copies `/opt/venv`.) (There is no `backend/.dockerignore` today, so `vendor/` is not excluded from the build context.)

- [ ] **Step 3: pkg/config/settings.py becomes a subclass**

Replace the whole file with:

```python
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
```

Field names are unchanged from v1 (env var contract with docker-compose and `scripts/e2e_local.sh`). The v1.13 construction-time `model_validator` is removed: the guard now runs in `create_app`'s lifespan via `validate_secrets()`.

Rewrite `tests/test_settings_guard.py`:

```python
"""The app must refuse to start in production with placeholder secrets."""
import pytest
from lich_core.errors import LichConfigError

from pkg.config.settings import Settings


def test_production_rejects_default_secret_key(monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.delenv("SECRET_KEY", raising=False)
    with pytest.raises(LichConfigError, match="placeholder"):
        Settings(_env_file=None).validate_secrets()


def test_production_boots_with_real_secrets(monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv("SECRET_KEY", "a" * 64)
    monkeypatch.setenv("JWT_SECRET_KEY", "b" * 64)
    s = Settings(_env_file=None)
    s.validate_secrets()
    assert s.environment == "production"


def test_development_allows_defaults(monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "development")
    Settings(_env_file=None).validate_secrets()
```

- [ ] **Step 4: Domain code points at lich_core (shims, not deletions)**

`internal/entities/base.py` (no Jinja needed):

```python
"""Re-export: BaseEntity lives in lich-core. Kept so `from .base import BaseEntity` keeps working
and so `lich make entity` (which checks for this file) still finds it."""
from lich_core.entities import BaseEntity  # noqa: F401
```

`pkg/errors/exceptions.py` (keeps `pkg/errors/__init__.py` and every existing import valid; class identity is shared with core so `except ConflictError` works across the boundary):

```python
"""Re-export: error types live in lich-core."""
from lich_core.errors import (  # noqa: F401
    AppException,
    AuthenticationError,
    AuthorizationError,
    ConflictError,
    ExternalServiceError,
    NotFoundError,
    RateLimitError,
    ValidationError,
)
```

`internal/ports/repositories.py`: change the header imports and the class line; keep every Jinja conditional that exists today:

```python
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
```

Delete the local `CacheRepository` class entirely (its `{%- if use_redis %}` block). `Repository.create(entity)` uses the parameter name `entity`, template used `user`: the SQLAlchemy/Beanie adapters call these positionally (verified in `user_repo.py`/`user_service.py`), so no adapter change is needed - but grep for `create(user=` before committing.

`internal/services/auth_deps.py`:
- jwt_builtin branch: keep the public function names/signatures so `api/http/auth.py` and `services/__init__.py` need no change; delegate to core:

```python
{%- elif cookiecutter.auth_strategy == 'jwt_builtin' %}
from datetime import timedelta
from lich_core.auth import create_access_token as _core_access, create_refresh_token as _core_refresh, decode_token
from lich_core.errors import AuthenticationError


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    """Create JWT access token (delegates to lich-core with this project's settings)."""
    return _core_access(data, settings, expires_delta)


def create_refresh_token(data: dict) -> str:
    """Create JWT refresh token."""
    return _core_refresh(data, settings)
```

  and in `get_current_user` replace the inline `jwt.decode(...)` + type check with `payload = decode_token(credentials.credentials, settings, expected_type="access")`, translating `AuthenticationError` into the same `HTTPException(401, "Invalid token")` the function raises today (the inline version also covers a missing `sub`, keep that check). The `can_login` -> 403 "Account is not active" check stays exactly as is (v1.15.3: `can_login` gates on `status == ACTIVE` only; `is_verified` is NOT a login gate - do not add one). `api/http/auth.py` `/refresh` still decodes with `jose.jwt` directly using `settings`; leave it (optional follow-up: use `decode_token(..., expected_type="refresh")`).
- keycloak branch: replace the per-request `httpx` JWKS fetch with a module-level verifier and keep the provisioning path:

```python
from lich_core.auth import KeycloakVerifier
from lich_core.errors import AuthenticationError, ExternalServiceError

verifier = KeycloakVerifier(settings.keycloak_url, settings.keycloak_realm, settings.keycloak_client_id)
...
    try:
        payload = await verifier.verify(credentials.credentials)
    except AuthenticationError:
        raise HTTPException(status_code=401, detail="Invalid token")
    except ExternalServiceError:
        raise HTTPException(status_code=503, detail="Identity provider unavailable")
    # then unchanged: sub check -> get_by_keycloak_id -> email claim check -> create_external_user(...)
```

  Remove the now-unused `import httpx` / `from jose import jwt, JWTError` in that branch.
- Do not touch `get_user_service` (v1.15.2 fix: session via `Depends(get_session)` so the post-yield commit runs). Repositories/services stay request-scoped; the container carries settings and true singletons only.

`api/middleware/__init__.py`: update the usage docstring so the rate-limit/security/csrf examples import from `lich_core.middleware`.

- [ ] **Step 5: UserService - leave it alone (the original plan's rewrite is obsolete)**

The original plan asked for a new `UserService.get_or_create_external_user` with a random password hash to fix a Keycloak "no-password crash". That is already fixed: v1.15.x ships `create_external_user(email, username, first_name, last_name, keycloak_id)` (no password field exists on the Keycloak `User`, `is_verified=True` because the IdP verified the email, idempotent on existing email, collision-safe usernames). Self-registration (`create_user`) correctly leaves `is_verified=False` since v1.15.3; Google OAuth users are `is_verified=True`. lich-core never creates users and must not set or default `is_verified`. Only change in this file: nothing (its `pkg.errors.exceptions` import keeps working through the shim).

- [ ] **Step 6: main.py on create_app + bootstrap**

Replace `main.py` with (Jinja structure of the original kept where it matters; `python main.py` remains the container CMD):

```python
"""
{{ cookiecutter.project_name }} - Backend API
FastAPI application with Lich Architecture (runtime provided by lich-core)
"""
import uvicorn
from lich_core import create_app

from pkg.config.settings import settings
from api.http import router as api_router
from internal.bootstrap import startup, shutdown

app = create_app(
    settings,
    routers=[api_router],
    on_startup=[startup],
    on_shutdown=[shutdown],
    title="{{ cookiecutter.project_name }} API",
)

# ============================================================
# OPTIONAL MIDDLEWARES - uncomment to enable
# (security headers + rate limiting are ON by default in create_app)
# ============================================================
# from lich_core.middleware import CSRFMiddleware
# app.add_middleware(CSRFMiddleware, secret_key=settings.secret_key)
# from api.middleware.timing import TimingMiddleware
# app.add_middleware(TimingMiddleware)
# from api.middleware.logging import RequestLoggingMiddleware
# app.add_middleware(RequestLoggingMiddleware)
# from api.middleware.audit import AuditMiddleware
# app.add_middleware(AuditMiddleware)
# from api.middleware.sanitize import SanitizeMiddleware
# app.add_middleware(SanitizeMiddleware)


if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host=settings.api_host,
        port=settings.api_port,
        reload=settings.debug,
    )
```

(`/health`, `/ready`, `/api/health`, `/api/ready` and the AppException handler come from create_app / the existing health router; `app.include_router(api_router, prefix="/api")` is now `create_app(routers=[api_router])`, mounted at `settings.api_prefix` which the template `Settings` pins to `/api`.)

Create `internal/bootstrap.py` (moves the old lifespan body; adds the close calls v1 never made):

```python
"""Startup/shutdown hooks passed to lich_core.create_app()."""
from lich_core import Container
{%- if cookiecutter.use_structured_logging == 'yes' %}
from pkg.logger.setup import setup_logging, get_logger
{%- endif %}


async def startup(container: Container) -> None:
    {%- if cookiecutter.use_structured_logging == 'yes' %}
    setup_logging()
    get_logger(__name__).info("Starting {{ cookiecutter.project_name }} API")
    {%- endif %}
    from internal.adapters.db.connection import init_db
    await init_db()
    {%- if cookiecutter.use_redis == 'yes' %}
    from internal.adapters.cache.redis_cache import init_redis
    await init_redis()
    {%- endif %}


async def shutdown(container: Container) -> None:
    {%- if cookiecutter.use_redis == 'yes' %}
    from internal.adapters.cache.redis_cache import close_redis
    await close_redis()
    {%- endif %}
    {%- if cookiecutter.database == 'mongodb' %}
    from internal.adapters.db.connection import close_db
    await close_db()
    {%- endif %}
```

Note on the lifespan-vs-tests behavior (verified in `scripts/e2e_local.sh` comments): the integration tests use `httpx.ASGITransport`, which does NOT run lifespan, so `init_db()` still has to be run explicitly before pytest in e2e (it already is, step 4b) and the secret guard never fires in tests.

- [ ] **Step 7: Delete the copies that now live in core and move their tests**

```bash
cd "template/{{cookiecutter.project_slug}}/backend"
git rm api/middleware/rate_limit.py api/middleware/security.py api/middleware/csrf.py tests/test_rate_limit.py
```

(`tests/test_rate_limit.py`'s two cases were ported into `core/tests/test_middleware.py` in Task 6; confirm they exist there first.) `timing.py`, `logging.py`, `audit.py`, `sanitize.py` stay copy-in.

- [ ] **Step 8: Verify by generation (all auth/db combos that import differently)**

```bash
rm -rf /tmp/lich-shrink-test && mkdir -p /tmp/lich-shrink-test
for combo in "postgresql jwt_builtin" "mongodb none" "postgresql keycloak"; do
  set -- $combo
  python -m cookiecutter template/ --no-input -o /tmp/lich-shrink-test project_slug="t_$1_$2" database=$1 auth_strategy=$2 use_redis=yes
done
grep -l "lich_core" /tmp/lich-shrink-test/*/backend/main.py
! grep -rq "class RateLimitMiddleware" /tmp/lich-shrink-test/*/backend/ && echo NO-COPY-IN-OK
```

Expected: 3 files listed; `NO-COPY-IN-OK`.

- [ ] **Step 9: Import smoke + unit tests against the local core, all three combos**

```bash
for d in /tmp/lich-shrink-test/*/backend; do
  ( cd "$d" && python -m venv .venv && . .venv/bin/activate \
    && pip install -q -e "/Users/babak/codes/DoTech/lich-framework/core[postgres,mongo,redis,auth]" \
    && pip install -q -r <(grep -v '^lich-core' requirements.txt) \
    && python -c "from main import app; print(type(app).__name__)" \
    && python -m pytest -q tests/test_settings_guard.py tests/test_user_entity.py tests/test_user_service.py tests/test_dto_validation.py )
done
```

Expected: `FastAPI` printed, tests pass for each combo (DB-backed tests are skipped/failing here without a DB; the full DB-backed run is Task 14). **Do NOT use `|| true`** (the original plan did; it hid install failures).

- [ ] **Step 10: Commit**

```bash
git add template/ core/
git commit -m "feat(template)!: generated projects run on lich-core (middleware, settings, errors, entity base, JWT/Keycloak helpers)"
```

Known behavior changes to call out in the changelog: security headers and rate limiting (60/min/IP) are now ON by default (v1 had them commented out); `Settings()` no longer raises at construction in production (raises at app startup); `docs_url` etc. unchanged.

---

## Task 14: Golden-path e2e with lich-core **[VERIFIED against v1.15.3 harness, 2026-12-28 - static read, not yet executed]**

**Files (read on 2026-12-28):**
- Modify: `scripts/e2e_local.sh`
- Modify: `.github/workflows/e2e.yml`

Facts about the current harness that the original Task 14 got wrong:
- The script's variables are `REPO_ROOT`, `WORKDIR`, `SLUG` (generated dir = `$WORKDIR/$SLUG`); there is no `GEN_DIR`.
- After step 1 the script has already `cd "$WORKDIR/$SLUG"`, so a bare `core/` path would not resolve - use `$REPO_ROOT/core`.
- The image is built by `docker build -t e2e-backend ./backend` (step 4); `pip install -r requirements.txt` happens inside the builder stage with only `requirements.txt` copied -> the vendoring has to go through the Dockerfile change in Task 13 Step 2 (`COPY vendor/` + `PIP_FIND_LINKS`), not a sed on `requirements.txt`.
- Matrix legs: `postgresql+jwt_builtin` and `mongodb+none` (keycloak is not covered by e2e; Task 13 Step 9 import smoke is its only check).
- `e2e.yml` runs on `pull_request` with a `paths:` filter (`cli/**`, `template/**`, `scripts/e2e_local.sh`, `.github/workflows/e2e.yml`) plus a nightly cron and `workflow_dispatch`; it installs `./cli` and `cookiecutter` only, and `python -m build` is installed by the script itself.

- [ ] **Step 1: Vendor the local lich-core wheel in e2e_local.sh**

Insert after step 1 (generation) and before step 2 ("Boot infra"):

```bash
echo "=== 1b. Build local lich-core wheel and vendor it into the backend build context ==="
python -m pip install --quiet build
mkdir -p backend/vendor
python -m build --wheel "$REPO_ROOT/core" --outdir "$PWD/backend/vendor"
ls backend/vendor
```

(`$PWD` is `$WORKDIR/$SLUG` at that point. The Dockerfile's `PIP_FIND_LINKS=/app/vendor` makes `lich-core>=0.1.0` resolve to this wheel; once `core-v0.1.0` is on PyPI the same line still works because pip considers both sources.) Nothing else in the script changes: `BACKEND_ENV`, the `init_db` pre-step (4b), in-image pytest (5), container start (6), `/api/health` wait (7) and register+login (8) remain as they are.

- [ ] **Step 2: Run both matrix legs locally**

Run: `./scripts/e2e_local.sh postgresql jwt_builtin && ./scripts/e2e_local.sh mongodb none`
Expected: each ends with `=== E2E PASSED (database=... auth=...) ===`, exit 0. Failures to expect first, in order of likelihood: (a) `/api/v1/v1/...` 404 -> `api_prefix` not `/api` (Task 11 gotcha); (b) postgres register 500 `can't subtract offset-naive and offset-aware datetimes` -> BaseEntity made tz-aware (Task 3); (c) mongo auth failure -> `authSource=admin` missing (Task 7); (d) in-image pytest 429s -> the shared module-level `app` hit the new default 60/min rate limit; count requests in `tests/test_api_integration.py` and, if needed, give `create_app` callers an env switch rather than weakening the limiter; (e) `Could not find a version that satisfies lich-core` -> `vendor/` not copied or `PIP_FIND_LINKS` missing. Treat a failure as a real regression - fix core/template, never weaken the script.

- [ ] **Step 3: Trigger e2e on core changes**

In `.github/workflows/e2e.yml` add `"core/**"` to the `pull_request.paths` list. (No other workflow change: the script builds the wheel itself.) Verify:

Run: `python -c "import yaml; d=yaml.safe_load(open('.github/workflows/e2e.yml')); print(d[True]['pull_request']['paths'])"`
Expected: list includes `core/**`.

- [ ] **Step 4: Commit**

```bash
git add scripts/e2e_local.sh .github/workflows/e2e.yml
git commit -m "test(e2e): golden path runs generated project against a locally built lich-core wheel"
```

---

## Task 15: VERSIONING.md + phase completion

**Files:**
- Create: `core/VERSIONING.md`
- Modify: `CHANGELOG.md`

- [ ] **Step 1: Write the versioning policy**

Create `core/VERSIONING.md`:

```markdown
# lich-core Versioning Policy

## Public API

The public API is exactly what `lich_core/__init__.py` re-exports (plus the
`lich_core.middleware`, `lich_core.auth`, `lich_core.ports`, `lich_core.entities`,
`lich_core.services` module exports). Anything else is private and may change
in any release.

## Semver

- **MAJOR**: breaking change to any public name, signature, or documented behavior.
- **MINOR**: new public API; deprecations announced.
- **PATCH**: bug fixes only.

## Deprecation policy

A public API is never removed without first emitting `DeprecationWarning` for at
least **one full MINOR version**. The warning names the replacement and the
removal version. Deprecations are listed in CHANGELOG.md under "Deprecated".

## Support window

The latest MINOR of the current MAJOR receives fixes. v1 copy-in projects
(pre-lich-core) are grandfathered and unaffected by this policy.

## Release procedure

Tag `core-vX.Y.Z` → `.github/workflows/publish-core.yml` builds, tests, and
publishes to PyPI (trusted publishing).
```

- [ ] **Step 2: Full verification suite**

Run: `cd core && python -m pytest -q && cd .. && ./scripts/e2e_local.sh postgresql jwt_builtin`
Expected: all core tests pass; e2e passes.

- [ ] **Step 3: Changelog + commit**

Add to `CHANGELOG.md` under a new `## lich-core [0.1.0]` heading:

```markdown
## lich-core [0.1.0] - <today's date>

### Added
- New `lich-core` runtime package (v2 Phase 0): BaseEntity, generic Repository/CacheRepository
  ports, BaseService, middleware (rate limit with idle-IP eviction + optional Redis backend,
  security headers, CSRF), LichSettings with production secret guard, JWT helpers,
  KeycloakVerifier with cached JWKS, DI container, `create_app()` factory,
  `lich.plugins` entry-point discovery.

### Changed
- **BREAKING (template only):** projects generated by `lich new` now depend on `lich-core`;
  copied-in middleware/config/errors/auth boilerplate removed from the template.
  Existing (v1) projects are unaffected (grandfathered).
```

```bash
git add core/VERSIONING.md CHANGELOG.md
git commit -m "docs(core): versioning + deprecation policy; changelog for 0.1.0"
```

- [ ] **Step 4: Report**

Report to the human: Phase 0 complete, list commits, core test count, e2e status. Tagging
`core-v0.1.0` (first PyPI publish) is a human decision — do NOT tag or publish.

---

## Spec coverage self-check (for the reviewer)

| Spec item (v2 §3 + Phase 0 table) | Task |
|---|---|
| 0.1 package skeleton + publish workflow | 1 |
| errors (implied by service base + guard) | 2 |
| 0.2 BaseEntity | 3 |
| 0.3 repository ports + service base | 4, 5 |
| 0.4 middleware (redis rate limit, headers, csrf) | 6 |
| 0.5 settings + change-me guard | 7 |
| 0.6 JWT + Keycloak adapters | 8, 9 |
| 0.7 create_app + DI container | 10, 11 |
| 0.8 plugin entry points | 12 |
| 0.9 template shrink | 13 |
| 0.10 golden-path e2e | 14 |
| 0.11 semver + deprecation doc | 15 |

Deviations from spec (intentional, YAGNI): `services/base.py` ships only `get_or_404`;
timing/logging/audit/sanitize middleware stay copy-in; no DB adapters extracted in Phase 0
(SQLAlchemy/Beanie repo bases deferred until the session-management shape settles post-v1-Phase 2).


---

## Minimal viable slice (added 2026-12-28)

Goal: a generated project really imports `lich_core` at runtime and both e2e legs stay green.

| Needed | Task | Why |
|---|---|---|
| yes | 1 | package, pins, CI job (publish workflow can wait) |
| yes | 2 | errors (config guard + AppException handler; template shim re-exports it) |
| yes | 3 | BaseEntity (naive UTC) |
| yes | 4 | Repository/CacheRepository (`UserRepository(Repository[User])`, redis adapter imports CacheRepository) |
| yes | 6 | rate limit + security headers (create_app imports them; CSRF file can ride along) |
| yes | 7 | LichSettings (template Settings subclasses it) |
| yes | 8 | JWT helpers (auth_deps delegates) |
| yes | 9 | KeycloakVerifier (keycloak branch of auth_deps; only the code, no e2e leg covers it) |
| yes | 10 | Container (create_app signature) |
| yes | 11 | create_app |
| yes | 13, 14 | template shrink + e2e wheel vendoring |
| later | 5 | BaseService only ships `get_or_404`; template UserService does not use it |
| yes | 12 | small (~100 lines); needed because frozen contract C5 makes `discover_plugins=True` the default |
| later | 15 | VERSIONING.md/changelog; publish to PyPI is a human step anyway |

If Task 5 is deferred, simply do not export `BaseService` from `lich_core.__init__` yet. Do not change `create_app` defaults: they are frozen in CONTRACTS C5.
