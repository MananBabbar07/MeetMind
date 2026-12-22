import hashlib
import secrets
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Literal

import jwt
from fastapi import status

from app.config import Settings
from app.errors import AppError

TokenType = Literal["access", "refresh"]


@dataclass(frozen=True, slots=True)
class TokenPayload:
    sub: uuid.UUID
    jti: str
    token_type: TokenType
    exp: int
    iat: int
    family_id: str | None = None


@dataclass(frozen=True, slots=True)
class MintedToken:
    token: str
    payload: TokenPayload


def create_access_token(user_id: uuid.UUID, settings: Settings) -> MintedToken:
    now = datetime.now(UTC)
    expires = now + timedelta(minutes=settings.access_token_expire_minutes)
    payload = TokenPayload(
        sub=user_id,
        jti=str(uuid.uuid4()),
        token_type="access",
        iat=int(now.timestamp()),
        exp=int(expires.timestamp()),
    )
    encoded = jwt.encode(
        {
            "sub": str(payload.sub),
            "jti": payload.jti,
            "type": payload.token_type,
            "iat": payload.iat,
            "exp": payload.exp,
        },
        settings.jwt_secret_key,
        algorithm=settings.jwt_algorithm,
    )
    return MintedToken(token=encoded, payload=payload)


def create_refresh_token(
    user_id: uuid.UUID,
    settings: Settings,
    family_id: str | None = None,
) -> MintedToken:
    now = datetime.now(UTC)
    expires = now + timedelta(days=settings.refresh_token_expire_days)
    resolved_family = family_id or str(uuid.uuid4())
    payload = TokenPayload(
        sub=user_id,
        jti=str(uuid.uuid4()),
        token_type="refresh",
        iat=int(now.timestamp()),
        exp=int(expires.timestamp()),
        family_id=resolved_family,
    )
    encoded = jwt.encode(
        {
            "sub": str(payload.sub),
            "jti": payload.jti,
            "type": payload.token_type,
            "family_id": resolved_family,
            "iat": payload.iat,
            "exp": payload.exp,
        },
        settings.jwt_secret_key,
        algorithm=settings.jwt_algorithm,
    )
    return MintedToken(token=encoded, payload=payload)


def decode_token(token: str, settings: Settings, expected_type: TokenType) -> TokenPayload:
    try:
        raw = jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm],
            options={"require": ["sub", "jti", "type", "exp", "iat"]},
        )
    except jwt.ExpiredSignatureError as exc:
        raise AppError(
            code="TOKEN_EXPIRED",
            message="Authentication token has expired",
            status_code=status.HTTP_401_UNAUTHORIZED,
        ) from exc
    except jwt.PyJWTError as exc:
        raise AppError(
            code="INVALID_TOKEN",
            message="Authentication token is invalid",
            status_code=status.HTTP_401_UNAUTHORIZED,
        ) from exc

    token_type = raw.get("type")
    if token_type != expected_type:
        raise AppError(
            code="INVALID_TOKEN_TYPE",
            message="Unexpected authentication token type",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )

    try:
        user_id = uuid.UUID(str(raw["sub"]))
    except ValueError as exc:
        raise AppError(
            code="INVALID_TOKEN",
            message="Authentication token subject is invalid",
            status_code=status.HTTP_401_UNAUTHORIZED,
        ) from exc

    family_id = raw.get("family_id")
    if expected_type == "refresh" and not isinstance(family_id, str):
        raise AppError(
            code="INVALID_TOKEN",
            message="Refresh token is missing family identifier",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )

    return TokenPayload(
        sub=user_id,
        jti=str(raw["jti"]),
        token_type=expected_type,
        exp=int(raw["exp"]),
        iat=int(raw["iat"]),
        family_id=str(family_id) if family_id is not None else None,
    )


def generate_opaque_token() -> str:
    return secrets.token_urlsafe(32)


def hash_opaque_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def remaining_ttl_seconds(exp_timestamp: int) -> int:
    now_ts = int(datetime.now(UTC).timestamp())
    return max(0, exp_timestamp - now_ts)
