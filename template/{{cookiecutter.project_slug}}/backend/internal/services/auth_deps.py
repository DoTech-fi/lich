"""
Authentication Dependencies for FastAPI.
Provides dependency injection for auth in route handlers.
"""
from typing import Optional
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
{%- if cookiecutter.auth_strategy == 'keycloak' %}
from lich_core.auth import KeycloakVerifier
from lich_core.errors import AuthenticationError, ExternalServiceError
{%- elif cookiecutter.auth_strategy == 'jwt_builtin' %}
from datetime import timedelta
from lich_core.auth import create_access_token as _core_access, create_refresh_token as _core_refresh, decode_token
from lich_core.errors import AuthenticationError
{%- endif %}

from pkg.config.settings import settings
from internal.entities.user import User, UserRole
from internal.services.user_service import UserService
{%- if cookiecutter.database == 'postgresql' %}
from sqlalchemy.ext.asyncio import AsyncSession
from internal.adapters.db.user_repo import SQLAlchemyUserRepository
from internal.adapters.db.connection import get_session
{%- else %}
from internal.adapters.db.user_repo import BeanieUserRepository
{%- endif %}


security = HTTPBearer(auto_error=False)
{%- if cookiecutter.auth_strategy == 'keycloak' %}

# Module-level verifier: caches the JWKS and enforces issuer, audience, expiry and typ=Bearer.
# Set KEYCLOAK_ISSUER when the token issuer URL differs from the internal KEYCLOAK_URL.
verifier = KeycloakVerifier(
    settings.keycloak_url,
    settings.keycloak_realm,
    settings.keycloak_client_id,
    issuer=settings.keycloak_issuer or None,
)
{%- endif %}


{%- if cookiecutter.database == 'postgresql' %}
async def get_user_service(session: AsyncSession = Depends(get_session)) -> UserService:
    """Dependency to get UserService instance.

    Takes the session via Depends(get_session) so FastAPI owns the generator's
    lifecycle and runs its post-yield commit after the request — a bare
    ``async for session in get_session()`` abandons the generator, so writes
    (e.g. register) flush but never commit.
    """
    return UserService(SQLAlchemyUserRepository(session))
{%- else %}
async def get_user_service() -> UserService:
    """Dependency to get UserService instance."""
    return UserService(BeanieUserRepository())
{%- endif %}


{%- if cookiecutter.auth_strategy == 'keycloak' %}


async def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
    user_service: UserService = Depends(get_user_service),
) -> User:
    """
    Get current authenticated user from Keycloak token.
    """
    if not credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
        )
    
    try:
        payload = await verifier.verify(credentials.credentials)
    except AuthenticationError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token",
        )
    except ExternalServiceError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Identity provider unavailable",
        )

    keycloak_id = payload.get("sub")
    if not keycloak_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token",
        )
    
    # Get or create user
    user = await user_service.user_repo.get_by_keycloak_id(keycloak_id)
    if not user and payload.get("email_verified") is not True:
        # Never provision/link by an email the identity provider has not verified (account takeover).
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Email not verified at the identity provider",
        )
    if not user:
        email = payload.get("email")
        if not email:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Token has no email claim",
            )
        user = await user_service.create_external_user(
            email=email,
            username=payload.get("preferred_username"),
            first_name=payload.get("given_name", ""),
            last_name=payload.get("family_name", ""),
            keycloak_id=keycloak_id,
        )

    return user


{%- elif cookiecutter.auth_strategy == 'jwt_builtin' %}


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    """Create JWT access token (delegates to lich-core with this project's settings)."""
    return _core_access(data, settings, expires_delta)


def create_refresh_token(data: dict) -> str:
    """Create JWT refresh token."""
    return _core_refresh(data, settings)


async def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
    user_service: UserService = Depends(get_user_service),
) -> User:
    """
    Get current authenticated user from JWT token.
    """
    if not credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
        )
    
    try:
        payload = decode_token(credentials.credentials, settings, expected_type="access")
    except AuthenticationError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token",
        )

    user_id = payload.get("sub")
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token",
        )

    from uuid import UUID
    try:
        user_uuid = UUID(user_id)
    except (ValueError, AttributeError, TypeError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token",
        )
    user = await user_service.get_user(user_uuid)

    if not user.can_login:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is not active",
        )

    return user


{%- elif cookiecutter.auth_strategy == 'none' %}


async def get_current_user() -> Optional[User]:
    """No authentication - returns None."""
    return None


{%- endif %}


async def get_current_active_user(
    current_user: User = Depends(get_current_user),
) -> User:
    """Ensure user is active."""
    {%- if cookiecutter.auth_strategy != 'none' %}
    if not current_user.can_login:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is not active",
        )
    {%- endif %}
    return current_user


async def get_admin_user(
    current_user: User = Depends(get_current_active_user),
) -> User:
    """Ensure user is an admin."""
    {%- if cookiecutter.auth_strategy != 'none' %}
    if not current_user.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access required",
        )
    {%- endif %}
    return current_user
