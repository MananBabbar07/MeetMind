import uuid

import sqlalchemy as sa
from fastapi import status
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings
from app.db.models.org import Membership, Organization
from app.db.models.user import User
from app.errors import AppError
from app.schemas.auth import MembershipSummary, TokenPairResponse
from app.security.passwords import hash_password, needs_rehash, verify_password
from app.security.token_store import TokenStore
from app.security.tokens import (
    TokenPayload,
    create_access_token,
    create_refresh_token,
    decode_token,
    remaining_ttl_seconds,
)
from app.services.audit import AuditService


class AuthService:
    def __init__(self, session: AsyncSession, redis: Redis, settings: Settings) -> None:
        self._session = session
        self._token_store = TokenStore(redis)
        self._settings = settings
        self._audit = AuditService(session)

    async def _issue_tokens(
        self,
        user_id: uuid.UUID,
        family_id: str | None = None,
    ) -> TokenPairResponse:
        access = create_access_token(user_id, self._settings)
        refresh = create_refresh_token(user_id, self._settings, family_id=family_id)
        refresh_ttl = remaining_ttl_seconds(refresh.payload.exp)
        await self._token_store.store_refresh_token(
            jti=refresh.payload.jti,
            user_id=str(user_id),
            family_id=refresh.payload.family_id or "",
            ttl_seconds=refresh_ttl,
        )
        return TokenPairResponse(
            access_token=access.token,
            refresh_token=refresh.token,
            expires_in=self._settings.access_token_expire_minutes * 60,
        )

    async def register(
        self,
        *,
        email: str,
        full_name: str,
        password: str,
        request_id: str | None = None,
        ip_address: str | None = None,
    ) -> tuple[User, TokenPairResponse]:
        normalized_email = email.strip().lower()
        existing = (
            await self._session.execute(sa.select(User).where(User.email == normalized_email))
        ).scalar_one_or_none()
        if existing is not None:
            raise AppError(
                code="EMAIL_ALREADY_REGISTERED",
                message="An account with this email already exists",
                status_code=status.HTTP_409_CONFLICT,
            )

        user = User(
            email=normalized_email,
            full_name=full_name.strip(),
            password_hash=hash_password(password),
        )
        self._session.add(user)
        await self._session.flush()

        tokens = await self._issue_tokens(user.id)
        await self._audit.record(
            action="auth.register",
            resource_type="user",
            resource_id=user.id,
            actor_user_id=user.id,
            request_id=request_id,
            ip_address=ip_address,
            details={"email": normalized_email},
        )
        await self._session.commit()
        return user, tokens

    async def login(
        self,
        *,
        email: str,
        password: str,
        request_id: str | None = None,
        ip_address: str | None = None,
    ) -> tuple[User, TokenPairResponse]:
        normalized_email = email.strip().lower()
        user = (
            await self._session.execute(sa.select(User).where(User.email == normalized_email))
        ).scalar_one_or_none()

        if user is None or not user.is_active or not verify_password(password, user.password_hash):
            await self._audit.record(
                action="auth.login.failed",
                resource_type="user",
                resource_id=user.id if user is not None else None,
                actor_user_id=user.id if user is not None else None,
                request_id=request_id,
                ip_address=ip_address,
                details={"email": normalized_email},
            )
            await self._session.commit()
            raise AppError(
                code="INVALID_CREDENTIALS",
                message="Invalid email or password",
                status_code=status.HTTP_401_UNAUTHORIZED,
            )

        if needs_rehash(user.password_hash):
            user.password_hash = hash_password(password)

        tokens = await self._issue_tokens(user.id)
        await self._audit.record(
            action="auth.login.succeeded",
            resource_type="user",
            resource_id=user.id,
            actor_user_id=user.id,
            request_id=request_id,
            ip_address=ip_address,
        )
        await self._session.commit()
        return user, tokens

    async def refresh(
        self,
        *,
        refresh_token: str,
        request_id: str | None = None,
        ip_address: str | None = None,
    ) -> TokenPairResponse:
        payload = decode_token(refresh_token, self._settings, expected_type="refresh")
        family_id = payload.family_id or ""
        ttl = remaining_ttl_seconds(payload.exp)
        result = await self._token_store.consume_refresh_token(
            jti=payload.jti,
            family_id=family_id,
            ttl_seconds=ttl,
        )
        if result.status == "reused":
            await self._audit.record(
                action="auth.refresh.reuse_detected",
                resource_type="user",
                resource_id=payload.sub,
                actor_user_id=payload.sub,
                request_id=request_id,
                ip_address=ip_address,
                details={"family_id": family_id},
            )
            await self._session.commit()
            raise AppError(
                code="REFRESH_TOKEN_REUSED",
                message="Refresh token reuse detected; session revoked",
                status_code=status.HTTP_401_UNAUTHORIZED,
            )
        if result.status != "ok":
            raise AppError(
                code="INVALID_REFRESH_TOKEN",
                message="Refresh token is invalid or revoked",
                status_code=status.HTTP_401_UNAUTHORIZED,
            )

        user = (
            await self._session.execute(sa.select(User).where(User.id == payload.sub))
        ).scalar_one_or_none()
        if user is None or not user.is_active:
            await self._token_store.revoke_family(family_id, ttl)
            raise AppError(
                code="USER_INACTIVE",
                message="User account is inactive",
                status_code=status.HTTP_401_UNAUTHORIZED,
            )

        tokens = await self._issue_tokens(user.id, family_id=family_id)
        await self._audit.record(
            action="auth.refresh",
            resource_type="user",
            resource_id=user.id,
            actor_user_id=user.id,
            request_id=request_id,
            ip_address=ip_address,
            details={"family_id": family_id},
        )
        await self._session.commit()
        return tokens

    async def logout(
        self,
        *,
        access_payload: TokenPayload,
        refresh_token: str | None = None,
        request_id: str | None = None,
        ip_address: str | None = None,
    ) -> None:
        access_ttl = remaining_ttl_seconds(access_payload.exp)
        await self._token_store.revoke_access_token(access_payload.jti, access_ttl)

        if refresh_token:
            try:
                refresh_payload = decode_token(
                    refresh_token, self._settings, expected_type="refresh"
                )
                if refresh_payload.sub == access_payload.sub and refresh_payload.family_id:
                    await self._token_store.revoke_family(
                        refresh_payload.family_id,
                        remaining_ttl_seconds(refresh_payload.exp),
                    )
            except AppError:
                pass

        await self._audit.record(
            action="auth.logout",
            resource_type="user",
            resource_id=access_payload.sub,
            actor_user_id=access_payload.sub,
            request_id=request_id,
            ip_address=ip_address,
        )
        await self._session.commit()

    async def get_memberships(self, user_id: uuid.UUID) -> list[MembershipSummary]:
        stmt = (
            sa.select(Membership, Organization)
            .join(Organization, Organization.id == Membership.org_id)
            .where(Membership.user_id == user_id)
            .order_by(Organization.name.asc())
        )
        rows = (await self._session.execute(stmt)).all()
        return [
            MembershipSummary(
                org_id=org.id,
                org_name=org.name,
                org_slug=org.slug,
                role=membership.role,
            )
            for membership, org in rows
        ]
