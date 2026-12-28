## ADDED Requirements

### Requirement: Template depends on lich-core
Generated backends SHALL import shared runtime from `lich_core`, keep only domain code (User entity/service/repository) locally,
and have a `main.py` that builds the app with `create_app()`. Template settings SHALL subclass `LichSettings` and set
`api_prefix="/api"`.

#### Scenario: no duplicated runtime
- WHEN a project is generated
- THEN it contains no local copy of rate-limit, security-headers, CSRF, JWT or Keycloak runtime code

#### Scenario: routes unchanged
- WHEN the generated app runs
- THEN `/api/v1/auth/register` and `/api/v1/auth/login` respond as in v1.15.3

### Requirement: Golden path stays green
The E2E golden path SHALL build the `lich-core` wheel, vendor it into the generated project's Docker build (`COPY vendor/`,
`PIP_FIND_LINKS`) and pass on both matrix legs.

#### Scenario: both legs
- WHEN e2e runs `postgresql+jwt_builtin` and `mongodb+none`
- THEN register, login and the generated test suite all pass

### Requirement: v1 projects untouched
Existing copy-in projects SHALL keep working with no change required.

#### Scenario: no forced migration
- WHEN a v1 project is upgraded to a lich CLI release containing this change
- THEN its code and runtime behaviour are unchanged
