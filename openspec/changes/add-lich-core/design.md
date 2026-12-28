# Design: lich-core

## Decisions
- **Library, not copy-in.** Generated projects depend on `lich-core` via pip; fixes ship with `pip install -U lich-core`.
- **De-Jinja.** Cookiecutter conditionals (postgres/mongo/redis/keycloak/jwt) become always-present optional settings
  fields and pip extras with the same field names and defaults, so `scripts/e2e_local.sh` env vars keep working.
- **Public API is frozen** by contract C5 (`create_app` signature, `Container`, `LichSettings.validate_secrets`,
  `LichPlugin`). Semver with a warn-one-minor deprecation policy.
- **Crash at boot, not per request.** `validate_secrets()` runs at lifespan startup and raises `LichConfigError`.
- **v1 grandfathered** (spec D13); lich-core's API is free of v1 constraints.

## Gotchas verified against v1.15.3
- Docker build copies only `requirements.txt` before `pip install`: the e2e must `COPY vendor/` and set `PIP_FIND_LINKS`.
- Template DB columns are naive UTC: `BaseEntity` timestamps must be naive UTC or postgres register returns 500.
- Mongo URL must keep `?authSource=admin`.
- Secret guard checks only secrets that exist for the chosen auth strategy (not `JWT_SECRET_KEY` for keycloak/none).
- The template router already carries `/v1/...`; template settings must pin `api_prefix="/api"` to avoid `/api/v1/v1/...`.
- `create_app` must expose `/ready`; `CacheRepository` must stay (redis adapter imports it).
- Kept as-is in template: rate-limiter eviction, `create_external_user`, `is_verified` untouched (v1.15.3 behavior).

## Risks
- Default 60 req/min may return 429 inside the in-image pytest run.
- Keycloak and `auth_proxy` branches have no e2e leg; `auth_proxy` has no `get_current_user` today (pre-existing bug).
- Rate limiter trusts the first `X-Forwarded-For` hop.
- Two plans use the `lich.plugins` group for different protocols (CLI sub-app vs `register(app, container)`); resolve before Phase 3.

## Open questions
- Publish `lich-core` to PyPI under that name (human step, after Task 15).
