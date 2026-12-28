import pytest

from lich_core.auth import create_access_token, create_refresh_token, decode_token
from lich_core.config import LichSettings
from lich_core.errors import AuthenticationError

SETTINGS = LichSettings(jwt_secret_key="unit-test-secret")


def test_access_token_roundtrip():
    token = create_access_token({"sub": "user-1"}, SETTINGS)
    payload = decode_token(token, SETTINGS, expected_type="access")
    assert payload["sub"] == "user-1"
    assert payload["type"] == "access"
    assert "exp" in payload


def test_refresh_token_roundtrip():
    token = create_refresh_token({"sub": "user-1"}, SETTINGS)
    payload = decode_token(token, SETTINGS, expected_type="refresh")
    assert payload["type"] == "refresh"


def test_wrong_type_rejected():
    token = create_refresh_token({"sub": "user-1"}, SETTINGS)
    with pytest.raises(AuthenticationError):
        decode_token(token, SETTINGS, expected_type="access")


def test_tampered_token_rejected():
    token = create_access_token({"sub": "user-1"}, SETTINGS)
    with pytest.raises(AuthenticationError):
        decode_token(token + "x", SETTINGS, expected_type="access")


def test_wrong_secret_rejected():
    token = create_access_token({"sub": "user-1"}, SETTINGS)
    other = LichSettings(jwt_secret_key="different-secret")
    with pytest.raises(AuthenticationError):
        decode_token(token, other, expected_type="access")
