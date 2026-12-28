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
import asyncio
import time
from typing import Optional

from jose import JWTError, jwt

from lich_core.errors import AuthenticationError, ExternalServiceError


class KeycloakVerifier:
    """Verifies Keycloak RS256 tokens; caches the realm JWKS with a TTL."""

    def __init__(
        self,
        url: str,
        realm: str,
        client_id: str,
        jwks_ttl_seconds: int = 3600,
        min_refetch_seconds: int = 30,
        issuer: Optional[str] = None,
    ):
        self.url = url.rstrip("/")
        self.realm = realm
        self.client_id = client_id
        self.jwks_ttl_seconds = jwks_ttl_seconds
        self.min_refetch_seconds = min_refetch_seconds
        # Pass `issuer` when the public URL in tokens differs from the internal `url` used to fetch JWKS.
        self.issuer = issuer or f"{self.url}/realms/{realm}"
        self._jwks: Optional[dict] = None
        self._jwks_fetched_at: float = 0.0
        self._last_refetch_attempt: float = 0.0
        self._fetch_lock = asyncio.Lock()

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
        if self._jwks is None or time.time() - self._jwks_fetched_at >= self.jwks_ttl_seconds:
            async with self._fetch_lock:  # single-flight: concurrent callers share one fetch
                if self._jwks is None or time.time() - self._jwks_fetched_at >= self.jwks_ttl_seconds:
                    self._jwks = await self._fetch_jwks()
                    self._jwks_fetched_at = time.time()
        return self._jwks

    async def verify(self, token: str) -> dict:
        """Verify signature/audience and return the claims dict.

        Raises AuthenticationError (bad token) or ExternalServiceError (Keycloak down).
        """
        jwks = await self._get_jwks()
        try:
            return self._decode(token, jwks)
        except JWTError:
            # Signing keys may have rotated: refetch once (rate limited so bad tokens can't hammer Keycloak).
            async with self._fetch_lock:
                # Re-check inside the lock; failed attempts count too, so an unreachable
                # Keycloak can't be hammered by a stream of bad tokens.
                last = max(self._jwks_fetched_at, self._last_refetch_attempt)
                if time.time() - last < self.min_refetch_seconds:
                    jwks = self._jwks
                else:
                    self._last_refetch_attempt = time.time()
                    self._jwks = jwks = await self._fetch_jwks()
                    self._jwks_fetched_at = time.time()
            try:
                return self._decode(token, jwks)
            except JWTError as exc:
                raise AuthenticationError("Invalid token") from exc

    def _decode(self, token: str, jwks: dict) -> dict:
        claims = jwt.decode(
            token,
            jwks,
            algorithms=["RS256"],
            audience=self.client_id,
            issuer=self.issuer,
            options={"require_aud": True, "require_iss": True, "require_exp": True},
        )
        # Keycloak access tokens are typ=Bearer; refresh and ID tokens must not authenticate API calls.
        if claims.get("typ") != "Bearer":
            raise JWTError("Invalid token type")
        return claims
