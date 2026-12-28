## 1. Package (plan Tasks 1-4)
- [ ] 1.1 `core/` skeleton, pins (bcrypt<4.1, beanie<2, pydantic[email]), CI job in `ci.yml`
- [ ] 1.2 Errors module incl. `LichConfigError`, `AppException` family
- [ ] 1.3 `BaseEntity` (naive UTC timestamps)
- [ ] 1.4 `Repository[E]` and `CacheRepository` ports

## 2. Runtime (plan Tasks 6-12)
- [ ] 2.1 Rate limit (TTL eviction, optional Redis), security headers, CSRF
- [ ] 2.2 `LichSettings` + `validate_secrets()` with v1 env names and `authSource=admin`
- [ ] 2.3 JWT helpers
- [ ] 2.4 Keycloak verifier (JWKS cache, provisioning callback)
- [ ] 2.5 `Container`
- [ ] 2.6 `create_app()` incl. `/health`, `/ready`, error handler, prefix test
- [ ] 2.7 Plugin discovery (`lich.plugins`)

## 3. Template and e2e (plan Tasks 13-14)
- [ ] 3.1 Shrink template to skeleton + domain code; `api_prefix="/api"`; rewrite `test_settings_guard.py`
- [ ] 3.2 e2e: build and vendor wheel, `COPY vendor/` + `PIP_FIND_LINKS` in both Dockerfiles, `$REPO_ROOT/core`
- [ ] 3.3 Both matrix legs green; check pytest-in-image is not hit by 429

## 4. Deferred
- [ ] 4.1 `BaseService` (plan Task 5; do not export from `lich_core` until done)
- [ ] 4.2 `VERSIONING.md`, changelog, PyPI publish workflow (plan Task 15; publishing is a human step)
