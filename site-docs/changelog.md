# Changelog

Recent releases. Full history: [CHANGELOG.md on GitHub](https://github.com/DoTech-fi/lich/blob/main/CHANGELOG.md).

## [1.15.3] - 2026-11-12

Security follow-up to 1.15.2.

### Security
- **Self-registration no longer forges email verification.** 1.15.2 activated new users by setting both `status=ACTIVE` and `is_verified=True`, which falsely marked an unverified, public-registration email as verified. Now `is_verified` stays `False` on self-registration (honest — no mailbox proof), and `User.can_login` gates on `status == ACTIVE` alone. Email verification is tracked separately and documented as a flow to wire up; never default `is_verified=True` for unauthenticated registrations.

## [1.15.2] - 2026-11-12

Template & golden-path repair. The e2e golden-path had been red since September; the original failure (missing `email-validator`) masked a cascade of latent bugs. The generated test suite had never fully run in CI, and the `auth=none` variant had never been generated-and-run at all. Both e2e matrix legs (`postgresql+jwt_builtin`, `mongodb+none`) are now green, and all 42 Dependabot alerts are cleared.

### Fixed
- **Generated backend ran broken out of the box.** `pydantic[email]` for `EmailStr`; pinned `bcrypt<4.1` (passlib incompat) and `beanie<2` (init_beanie API change); added root `/ready` endpoint; `mongodb_url` now sets `authSource=admin`.
- **Auth actually works now.** `get_user_service` injected the DB session via `Depends(get_session)` so the per-request commit runs (register was never committed → login 401); self-registered users are activated on creation (no verification flow exists → previously 403 "Account is not active").
- **`auth=none` variant was structurally broken** — the app could not import. `auth_deps` now selects `BeanieUserRepository` for MongoDB; `auth.py` gates `/me`+`/logout` behind auth; test suite gates `LoginRequest`/password/auth-endpoint tests by auth strategy.
- **Generated test suite** — removed a session-polluting `sys.modules` settings mock, fixed weak-password / invalid-UUID / sync-vs-async-mock test bugs exposed once the suite actually ran.

### Changed
- **Generated frontends** — `admin` on Next.js `^15.5.28` (was 14), `landing` on Astro `^7.3.2` (was 4); both build clean. Clears all 42 Dependabot alerts (3 critical + 11 high).
- **e2e runner** — initializes the DB schema before pytest (tests drive the app via httpx `ASGITransport`, which skips the lifespan that calls `init_db`).

## [1.15.1] - 2026-11-12

Maintenance release — unblocks fresh installs and turns CI green again after four months of upstream dependency drift. No feature changes.

### Fixed
- **MCP server broken on fresh installs**: `mcp` was pinned `>=0.1.0` with no upper bound, so new installs pulled `mcp` 2.x, which renamed `FastMCP` → `MCPServer` and crashed `lich.mcp.server` on import. Pinned `mcp>=0.1.0,<2`.
- **README install command**: `pip install lich-cli` → `pip install lich` (the `lich-cli` package does not exist on PyPI).
- **Test suite under current typer/click**: `typer.exceptions.Exit` is now a distinct class from `click.exceptions.Exit`; assertions in `test_common_and_extras.py` updated to expect `typer.Exit` (what the code actually raises).

### Changed
- **Lint clean under current Ruff**: moved late `lich.commands.common` imports to the top of their modules (E402), removed unused imports/variables (F401/F841).

### Removed
- **Stale `nextjs.yml` workflow**: a GitHub-default "Deploy Next.js site to Pages" workflow that failed on every push (no root `package.json`). Docs deploy via `docs.yml` (MkDocs) is the real site.

