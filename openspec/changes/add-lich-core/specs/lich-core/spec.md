## ADDED Requirements

### Requirement: Package and versioning
The system SHALL provide a pip package `lich-core` (import `lich_core`) in `core/`, independent of the `lich` CLI package, at
version `0.1.0` and following semver with a deprecation policy of one minor version of warnings before removal.

#### Scenario: install and import
- WHEN `pip install ./core` runs on Python 3.10+
- THEN `import lich_core` succeeds and `lich_core.__version__` is `0.1.0`

### Requirement: App factory
The system SHALL provide `create_app(settings, *, routers, container, on_startup, on_shutdown, middleware, discover_plugins=True, title)`
returning a FastAPI app that wires CORS, security headers and rate limiting by default, mounts routers at `settings.api_prefix`,
serves `/health` and `/ready`, and maps `AppException` subclasses to JSON responses.

#### Scenario: defaults are secure
- WHEN an app is created with no middleware config
- THEN responses carry the OWASP security headers and requests are rate limited

#### Scenario: prefix
- WHEN `create_app(LichSettings(api_prefix="/api"), routers=[router_with_v1_prefix])` serves `/api/v1/things`
- THEN the route responds 200

#### Scenario: not found
- WHEN a handler raises `NotFoundError`
- THEN the response is a 404 JSON body

### Requirement: Startup secret guard
`LichSettings.validate_secrets()` SHALL raise `LichConfigError` when `environment` is "production" (case-insensitive) and any
secret relevant to the chosen auth strategy contains "change-me". `create_app` SHALL call it at lifespan startup.

#### Scenario: production with default secret
- WHEN environment is production and `JWT_SECRET_KEY` is `change-me-...` with jwt_builtin auth
- THEN app startup fails with `LichConfigError`

#### Scenario: irrelevant secret ignored
- WHEN auth is keycloak or none and `JWT_SECRET_KEY` is `change-me`
- THEN startup succeeds

#### Scenario: settings compatibility
- WHEN `DB_HOST`, `MONGODB_HOST`, `REDIS_HOST`, `JWT_SECRET_KEY` and the other v1 env names are set
- THEN the corresponding settings fields are populated, and the Mongo URL ends with `?authSource=admin`

### Requirement: Rate limiting
The rate-limit middleware SHALL evict stale client entries (no unbounded memory growth) and MAY use Redis as a backend.

#### Scenario: stale eviction
- WHEN a client IP has been idle past the window
- THEN its entry is removed on a later request

### Requirement: Entities and repositories
`BaseEntity` SHALL provide `id`, naive-UTC `created_at`/`updated_at` and `touch()`. The package SHALL export generic
`Repository[E]` and `CacheRepository` ports.

#### Scenario: touch
- WHEN `touch()` is called
- THEN `updated_at` advances and stays timezone-naive

### Requirement: Auth helpers
The system SHALL provide JWT access/refresh create/decode helpers with explicit settings, and a `KeycloakVerifier` that caches
JWKS and accepts a provisioning callback for external users.

#### Scenario: expired token
- WHEN an expired access token is decoded
- THEN decoding raises an auth error

### Requirement: Container
`Container` SHALL support `register`, `register_factory` and `resolve` by type key.

#### Scenario: factory
- WHEN a factory is registered for a type and resolved twice
- THEN the factory produces the instance(s) as registered and an unregistered key raises a clear error

### Requirement: Plugins
`create_app` SHALL load entry points in group `lich.plugins` implementing `register(app, container)`; a plugin that fails is
logged and skipped, never fatal.

#### Scenario: broken plugin
- WHEN a discovered plugin raises during `register`
- THEN the app still starts and the failure is logged
