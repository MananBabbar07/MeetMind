from fastapi import APIRouter, Depends, status
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import (
    get_app_settings,
    get_client_ip,
    get_current_access_payload,
    get_current_user,
    get_request_id,
)
from app.cache.redis import get_redis
from app.config import Settings
from app.db.models.user import User
from app.db.session import get_db_session
from app.schemas.auth import (
    AuthResponse,
    LoginRequest,
    LogoutRequest,
    MeResponse,
    RefreshRequest,
    RegisterRequest,
    TokenPairResponse,
    UserResponse,
)
from app.schemas.common import MessageResponse
from app.security.rate_limit import enforce_rate_limit
from app.security.tokens import TokenPayload
from app.services.auth import AuthService

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
async def register(
    body: RegisterRequest,
    session: AsyncSession = Depends(get_db_session),
    redis: Redis = Depends(get_redis),
    settings: Settings = Depends(get_app_settings),
    request_id: str | None = Depends(get_request_id),
    ip_address: str | None = Depends(get_client_ip),
) -> AuthResponse:
    if settings.rate_limit_enabled:
        await enforce_rate_limit(
            redis,
            bucket="auth",
            identifier=ip_address or "unknown",
            limit=settings.rate_limit_auth_per_minute,
        )
    service = AuthService(session, redis, settings)
    user, tokens = await service.register(
        email=str(body.email),
        full_name=body.full_name,
        password=body.password,
        request_id=request_id,
        ip_address=ip_address,
    )
    return AuthResponse(user=UserResponse.model_validate(user), tokens=tokens)


@router.post("/login", response_model=AuthResponse)
async def login(
    body: LoginRequest,
    session: AsyncSession = Depends(get_db_session),
    redis: Redis = Depends(get_redis),
    settings: Settings = Depends(get_app_settings),
    request_id: str | None = Depends(get_request_id),
    ip_address: str | None = Depends(get_client_ip),
) -> AuthResponse:
    if settings.rate_limit_enabled:
        await enforce_rate_limit(
            redis,
            bucket="auth",
            identifier=ip_address or "unknown",
            limit=settings.rate_limit_auth_per_minute,
        )
    service = AuthService(session, redis, settings)
    user, tokens = await service.login(
        email=str(body.email),
        password=body.password,
        request_id=request_id,
        ip_address=ip_address,
    )
    return AuthResponse(user=UserResponse.model_validate(user), tokens=tokens)


@router.post("/refresh", response_model=TokenPairResponse)
async def refresh(
    body: RefreshRequest,
    session: AsyncSession = Depends(get_db_session),
    redis: Redis = Depends(get_redis),
    settings: Settings = Depends(get_app_settings),
    request_id: str | None = Depends(get_request_id),
    ip_address: str | None = Depends(get_client_ip),
) -> TokenPairResponse:
    service = AuthService(session, redis, settings)
    return await service.refresh(
        refresh_token=body.refresh_token,
        request_id=request_id,
        ip_address=ip_address,
    )


@router.post("/logout", response_model=MessageResponse)
async def logout(
    body: LogoutRequest,
    access_payload: TokenPayload = Depends(get_current_access_payload),
    session: AsyncSession = Depends(get_db_session),
    redis: Redis = Depends(get_redis),
    settings: Settings = Depends(get_app_settings),
    request_id: str | None = Depends(get_request_id),
    ip_address: str | None = Depends(get_client_ip),
) -> MessageResponse:
    service = AuthService(session, redis, settings)
    await service.logout(
        access_payload=access_payload,
        refresh_token=body.refresh_token,
        request_id=request_id,
        ip_address=ip_address,
    )
    return MessageResponse(message="Logged out")


@router.get("/me", response_model=MeResponse)
async def me(
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    redis: Redis = Depends(get_redis),
    settings: Settings = Depends(get_app_settings),
) -> MeResponse:
    service = AuthService(session, redis, settings)
    memberships = await service.get_memberships(user.id)
    return MeResponse(user=UserResponse.model_validate(user), memberships=memberships)
