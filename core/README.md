# lich-core

Lich runtime library, version 0.1.0: domain entities, repository ports,
settings with startup secret validation, middleware, auth helpers, dependency
container, application factory, and runtime plugins.

Install with `pip install -e "core[dev,postgres,redis,auth]"` from the repository
root. Run `pytest` from `core/` and `ruff check core` from the root.

Optional extras: `postgres`, `mongo`, `redis`, and `auth`.
Existing v1 copy-in projects are unaffected.
