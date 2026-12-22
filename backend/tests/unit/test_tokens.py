import uuid
from datetime import UTC, datetime, timedelta

import jwt
import pytest

from app.config import Settings
from app.errors import AppError
from app.security.tokens import (
    create_access_token,
    create_refresh_token,
    decode_token,
    generate_opaque_token,
    hash_opaque_token,
    remaining_ttl_seconds,
)


def _settings() -> Settings:
    return Settings(
        jwt_secret_key="unit-test-secret-key-at-least-thirty-two-bytes",
        access_token_expire_minutes=15,
        refresh_token_expire_days=7,
    )


def test_access_token_roundtrip() -> None:
    settings = _settings()
    user_id = uuid.uuid4()
    minted = create_access_token(user_id, settings)
    decoded = decode_token(minted.token, settings, expected_type="access")
    assert decoded.sub == user_id
    assert decoded.jti == minted.payload.jti
    assert decoded.token_type == "access"
    assert decoded.family_id is None
    assert remaining_ttl_seconds(decoded.exp) > 0


def test_refresh_token_roundtrip_and_family_preservation() -> None:
    settings = _settings()
    user_id = uuid.uuid4()
    first = create_refresh_token(user_id, settings)
    second = create_refresh_token(user_id, settings, family_id=first.payload.family_id)
    assert first.payload.family_id is not None
    assert second.payload.family_id == first.payload.family_id
    assert first.payload.jti != second.payload.jti
    decoded = decode_token(second.token, settings, expected_type="refresh")
    assert decoded.family_id == first.payload.family_id


def test_wrong_token_type_rejected() -> None:
    settings = _settings()
    minted = create_access_token(uuid.uuid4(), settings)
    with pytest.raises(AppError) as exc_info:
        decode_token(minted.token, settings, expected_type="refresh")
    assert exc_info.value.code == "INVALID_TOKEN_TYPE"


def test_expired_token_rejected() -> None:
    settings = _settings()
    now = datetime.now(UTC)
    expired = jwt.encode(
        {
            "sub": str(uuid.uuid4()),
            "jti": str(uuid.uuid4()),
            "type": "access",
            "iat": int((now - timedelta(minutes=20)).timestamp()),
            "exp": int((now - timedelta(minutes=5)).timestamp()),
        },
        settings.jwt_secret_key,
        algorithm=settings.jwt_algorithm,
    )
    with pytest.raises(AppError) as exc_info:
        decode_token(expired, settings, expected_type="access")
    assert exc_info.value.code == "TOKEN_EXPIRED"


def test_invalid_signature_and_missing_family_rejected() -> None:
    settings = _settings()
    with pytest.raises(AppError) as exc_info:
        decode_token("not.a.jwt", settings, expected_type="access")
    assert exc_info.value.code == "INVALID_TOKEN"

    now = datetime.now(UTC)
    no_family = jwt.encode(
        {
            "sub": str(uuid.uuid4()),
            "jti": str(uuid.uuid4()),
            "type": "refresh",
            "iat": int(now.timestamp()),
            "exp": int((now + timedelta(hours=1)).timestamp()),
        },
        settings.jwt_secret_key,
        algorithm=settings.jwt_algorithm,
    )
    with pytest.raises(AppError) as exc_info:
        decode_token(no_family, settings, expected_type="refresh")
    assert exc_info.value.code == "INVALID_TOKEN"


def test_opaque_token_hashing() -> None:
    first = generate_opaque_token()
    second = generate_opaque_token()
    assert first != second
    assert hash_opaque_token(first) == hash_opaque_token(first)
    assert hash_opaque_token(first) != hash_opaque_token(second)
