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


async def test_key_rotation_triggers_one_refetch_then_succeeds():
    from jose import JWTError

    v = make_verifier(min_refetch_seconds=0)
    calls = []

    def fake_decode(token, jwks):
        calls.append(jwks)
        if jwks is OLD:
            raise JWTError("no matching key")
        return {"sub": "u1"}

    OLD, NEW = {"keys": ["old"]}, {"keys": ["new"]}
    v._decode = fake_decode
    fetch = AsyncMock(side_effect=[OLD, NEW])
    with patch.object(v, "_fetch_jwks", new=fetch):
        claims = await v.verify("tok")
    assert claims == {"sub": "u1"} and fetch.await_count == 2


async def test_refetch_is_rate_limited():
    from jose import JWTError

    v = make_verifier(min_refetch_seconds=3600)
    v._decode = lambda t, j: (_ for _ in ()).throw(JWTError("bad"))
    fetch = AsyncMock(return_value=JWKS)
    with patch.object(v, "_fetch_jwks", new=fetch):
        with pytest.raises(AuthenticationError):
            await v.verify("tok")
    assert fetch.await_count == 1


def _rsa_pair():
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import rsa
    from jose import jwk

    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    pem = key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    )
    pub = jwk.construct(key.public_key().public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
    ), "RS256").to_dict()
    pub["kid"] = "k1"
    return pem, {"keys": [pub]}


def _token(pem, **over):
    from jose import jwt as j

    claims = {
        "iss": "http://keycloak:8080/realms/test",
        "aud": "test-web",
        "exp": int(time.time()) + 300,
        "typ": "Bearer",
        "sub": "u1",
    }
    claims.update(over)
    claims = {k: v for k, v in claims.items() if v is not None}
    return j.encode(claims, pem, algorithm="RS256", headers={"kid": "k1"})


@pytest.mark.parametrize(
    "over",
    [
        {"iss": "http://evil/realms/test"},
        {"aud": "other-client"},
        {"aud": None},
        {"typ": "Refresh"},
        {"exp": None},
    ],
)
async def test_verify_rejects_bad_claims(over):
    pem, jwks = _rsa_pair()
    v = make_verifier(min_refetch_seconds=3600)
    with patch.object(v, "_fetch_jwks", new=AsyncMock(return_value=jwks)):
        with pytest.raises(AuthenticationError):
            await v.verify(_token(pem, **over))


async def test_verify_accepts_valid_access_token():
    pem, jwks = _rsa_pair()
    v = make_verifier()
    with patch.object(v, "_fetch_jwks", new=AsyncMock(return_value=jwks)):
        assert (await v.verify(_token(pem)))["sub"] == "u1"
