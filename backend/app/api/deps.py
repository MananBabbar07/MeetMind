from fastapi import Depends, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.cache.redis import get_redis
from app.config import Settings, get_settings
from app.db.models.user import User
from app.db.session import get_db_session
from app.errors import AppError
from app.security.token_store import TokenStore
from app.security.tokens import TokenPayload, decode_token

bearer_scheme = HTTPBearer(auto_error=False)


def get_app_settings() -> Settings:
    return get_settings()


def get_request_id(request: Request) -> str | None:
    return getattr(request.state, "request_id", None)


def get_client_ip(request: Request) -> str | None:
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else None


async def get_current_access_payload(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    redis: Redis = Depends(get_redis),
    settings: Settings = Depends(get_app_settings),
) -> TokenPayload:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise AppError(
            code="AUTHENTICATION_REQUIRED",
            message="Bearer authentication token is required",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )
    payload = decode_token(credentials.credentials, settings, expected_type="access")
    store = TokenStore(redis)
    if await store.is_access_token_revoked(payload.jti):
        raise AppError(
            code="TOKEN_REVOKED",
            message="Authentication token has been revoked",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )
    return payload


async def get_current_user(
    payload: TokenPayload = Depends(get_current_access_payload),
    session: AsyncSession = Depends(get_db_session),
) -> User:
    user = await session.get(User, payload.sub)
    if user is None or not user.is_active:
        raise AppError(
            code="USER_NOT_FOUND",
            message="Authenticated user is not active",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )
    return user
