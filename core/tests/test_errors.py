from lich_core.errors import (
    AppException,
    AuthenticationError,
    AuthorizationError,
    ConflictError,
    ExternalServiceError,
    LichConfigError,
    NotFoundError,
    RateLimitError,
    ValidationError,
)


def test_not_found_with_id():
    err = NotFoundError("User", "abc-123")
    assert err.status_code == 404
    assert err.code == "NOT_FOUND"
    assert "abc-123" in err.message


def test_to_dict_shape():
    err = ValidationError("bad input", details={"field": "email"})
    assert err.to_dict() == {
        "error": {"code": "VALIDATION_ERROR", "message": "bad input", "details": {"field": "email"}}
    }


def test_status_codes():
    assert AuthenticationError().status_code == 401
    assert AuthorizationError().status_code == 403
    assert ConflictError().status_code == 409
    assert RateLimitError().status_code == 429
    assert ExternalServiceError().status_code == 503


def test_config_error_is_not_app_exception():
    # Config errors must crash startup, not become a 500 JSON response.
    assert not issubclass(LichConfigError, AppException)
    assert issubclass(LichConfigError, RuntimeError)
