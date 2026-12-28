# Add lich-core: the shared runtime that makes Lich a framework

## Why
Today `lich init` copies all runtime code (entities, repositories, middleware, auth, config, app wiring) into every generated
project. After that the project is disconnected from Lich: a fix such as the rate-limiter memory leak (and the security
defaults that were commented out in `main.py`) never reaches existing projects, and AI codegen must emit about 200 lines of
boilerplate per entity. Lich is therefore a toolkit, not a framework.

## What changes
- New `core/` package `lich-core` (import name `lich_core`, starts at 0.1.0, 1.0.0 at v2 GA), independent of the `cli/` package.
- It contains: errors, `BaseEntity`, generic `Repository`/`CacheRepository` ports, rate-limit/security-headers/CSRF
  middleware, `LichSettings` with a startup secret guard, JWT helpers, a Keycloak verifier with a JWKS cache, a DI
  `Container`, a `create_app()` factory and `lich.plugins` entry-point discovery. `BaseService` is deferred.
- The template shrinks to skeleton + domain code that imports `lich_core`; generated `main.py` calls `create_app()`.
- The golden-path e2e builds and vendors the `lich-core` wheel so both matrix legs run against it.
- v1 copy-in projects are NOT touched. `lich adopt --core` is a later, optional change.

Plan, tasks and verified file-level details: `docs/superpowers/plans/2026-07-10-v2-phase0-lich-core.md` (verified against
v1.15.3 on 2026-12-28). Interfaces: frozen contract C5 in `2026-07-10-CONTRACTS.md`.

## Impact
- Affected specs: `lich-core` (new), `project-template` (new)
- Affected code: new `core/`; `template/{{cookiecutter.project_slug}}/backend/**`; `scripts/e2e_local.sh`; `.github/workflows/ci.yml`
- Breaking for new projects only: rate limiting and security headers become on by default; secret validation moves from
  import time to app startup.
