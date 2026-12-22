import uuid
from datetime import UTC, datetime, timedelta

import sqlalchemy as sa
from fastapi import status
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.authz.policies import can_assign_org_role, can_manage_member
from app.config import Settings
from app.db.models.org import Membership, Organization, OrgInvitation, OrgRole
from app.db.models.policy import OrgPolicy
from app.db.models.user import User
from app.errors import AppError
from app.schemas.org import OrgMemberResponse
from app.security.tokens import generate_opaque_token, hash_opaque_token
from app.services.audit import AuditService
from app.services.quotas import QuotaService


class OrgService:
    def __init__(self, session: AsyncSession, redis: Redis, settings: Settings) -> None:
        self._session = session
        self._settings = settings
        self._audit = AuditService(session)
        self._quotas = QuotaService(session, redis, settings)

    async def create_org(
        self,
        *,
        name: str,
        slug: str,
        creator: User,
        request_id: str | None = None,
        ip_address: str | None = None,
    ) -> Organization:
        normalized_slug = slug.strip().lower()
        existing = (
            await self._session.execute(
                sa.select(Organization).where(Organization.slug == normalized_slug)
            )
        ).scalar_one_or_none()
        if existing is not None:
            raise AppError(
                code="ORG_SLUG_TAKEN",
                message="An organization with this slug already exists",
                status_code=status.HTTP_409_CONFLICT,
            )

        org = Organization(name=name.strip(), slug=normalized_slug, created_by=creator.id)
        self._session.add(org)
        await self._session.flush()

        self._session.add(Membership(org_id=org.id, user_id=creator.id, role=OrgRole.OWNER))
        self._session.add(OrgPolicy(org_id=org.id))
        await self._quotas.ensure_default_quota(org.id)
        await self._audit.record(
            action="org.created",
            resource_type="organization",
            resource_id=org.id,
            org_id=org.id,
            actor_user_id=creator.id,
            request_id=request_id,
            ip_address=ip_address,
            details={"slug": org.slug},
        )
        await self._session.commit()
        return org

    async def list_user_orgs(self, user_id: uuid.UUID) -> list[Organization]:
        stmt = (
            sa.select(Organization)
            .join(Membership, Membership.org_id == Organization.id)
            .where(Membership.user_id == user_id)
            .order_by(Organization.name.asc())
        )
        return list((await self._session.execute(stmt)).scalars().all())

    async def get_org(self, org_id: uuid.UUID) -> Organization:
        org = (
            await self._session.execute(sa.select(Organization).where(Organization.id == org_id))
        ).scalar_one_or_none()
        if org is None:
            raise AppError(
                code="ORG_NOT_FOUND",
                message="Organization not found",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        return org

    async def update_org(
        self,
        *,
        org_id: uuid.UUID,
        name: str | None,
        actor: User,
        request_id: str | None = None,
        ip_address: str | None = None,
    ) -> Organization:
        org = await self.get_org(org_id)
        if name is not None:
            org.name = name.strip()
        await self._audit.record(
            action="org.updated",
            resource_type="organization",
            resource_id=org.id,
            org_id=org.id,
            actor_user_id=actor.id,
            request_id=request_id,
            ip_address=ip_address,
            details={"name": org.name},
        )
        await self._session.commit()
        return org

    async def list_members(self, org_id: uuid.UUID) -> list[OrgMemberResponse]:
        stmt = (
            sa.select(Membership, User)
            .join(User, User.id == Membership.user_id)
            .where(Membership.org_id == org_id)
            .order_by(User.email.asc())
        )
        rows = (await self._session.execute(stmt)).all()
        return [
            OrgMemberResponse(
                id=membership.id,
                org_id=membership.org_id,
                user_id=user.id,
                email=user.email,
                full_name=user.full_name,
                role=membership.role,
                created_at=membership.created_at,
                updated_at=membership.updated_at,
            )
            for membership, user in rows
        ]

    async def invite_member(
        self,
        *,
        org_id: uuid.UUID,
        email: str,
        role: OrgRole,
        actor: User,
        actor_role: OrgRole,
        request_id: str | None = None,
        ip_address: str | None = None,
    ) -> tuple[OrgInvitation, str]:
        if not can_assign_org_role(actor_role, role):
            raise AppError(
                code="FORBIDDEN_ROLE_ASSIGNMENT",
                message="You cannot invite a member with this role",
                status_code=status.HTTP_403_FORBIDDEN,
            )

        normalized_email = email.strip().lower()
        existing_member = (
            await self._session.execute(
                sa.select(Membership)
                .join(User, User.id == Membership.user_id)
                .where(Membership.org_id == org_id, User.email == normalized_email)
            )
        ).scalar_one_or_none()
        if existing_member is not None:
            raise AppError(
                code="ALREADY_MEMBER",
                message="User is already a member of this organization",
                status_code=status.HTTP_409_CONFLICT,
            )

        raw_token = generate_opaque_token()
        invitation = OrgInvitation(
            org_id=org_id,
            email=normalized_email,
            role=role,
            token_hash=hash_opaque_token(raw_token),
            invited_by=actor.id,
            expires_at=datetime.now(UTC) + timedelta(hours=self._settings.invitation_expire_hours),
        )
        self._session.add(invitation)
        await self._session.flush()

        await self._audit.record(
            action="member.invited",
            resource_type="org_invitation",
            resource_id=invitation.id,
            org_id=org_id,
            actor_user_id=actor.id,
            request_id=request_id,
            ip_address=ip_address,
            details={"email": normalized_email, "role": role.value},
        )
        await self._session.commit()
        return invitation, raw_token

    async def accept_invitation(
        self,
        *,
        raw_token: str,
        user: User,
        request_id: str | None = None,
        ip_address: str | None = None,
    ) -> Membership:
        token_hash = hash_opaque_token(raw_token)
        invitation = (
            await self._session.execute(
                sa.select(OrgInvitation).where(OrgInvitation.token_hash == token_hash)
            )
        ).scalar_one_or_none()
        if invitation is None:
            raise AppError(
                code="INVITATION_NOT_FOUND",
                message="Invitation token is invalid",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        if invitation.accepted_at is not None:
            raise AppError(
                code="INVITATION_ALREADY_ACCEPTED",
                message="Invitation has already been accepted",
                status_code=status.HTTP_409_CONFLICT,
            )
        if invitation.expires_at <= datetime.now(UTC):
            raise AppError(
                code="INVITATION_EXPIRED",
                message="Invitation has expired",
                status_code=status.HTTP_410_GONE,
            )
        if invitation.email.lower() != user.email.lower():
            raise AppError(
                code="INVITATION_EMAIL_MISMATCH",
                message="Invitation email does not match authenticated user",
                status_code=status.HTTP_403_FORBIDDEN,
            )

        existing = (
            await self._session.execute(
                sa.select(Membership).where(
                    Membership.org_id == invitation.org_id,
                    Membership.user_id == user.id,
                )
            )
        ).scalar_one_or_none()
        if existing is not None:
            raise AppError(
                code="ALREADY_MEMBER",
                message="User is already a member of this organization",
                status_code=status.HTTP_409_CONFLICT,
            )

        membership = Membership(
            org_id=invitation.org_id,
            user_id=user.id,
            role=invitation.role,
        )
        invitation.accepted_at = datetime.now(UTC)
        self._session.add(membership)
        await self._session.flush()

        await self._audit.record(
            action="member.joined",
            resource_type="membership",
            resource_id=membership.id,
            org_id=invitation.org_id,
            actor_user_id=user.id,
            request_id=request_id,
            ip_address=ip_address,
            details={"role": membership.role.value, "invitation_id": str(invitation.id)},
        )
        await self._session.commit()
        return membership

    async def _count_owners(self, org_id: uuid.UUID) -> int:
        stmt = (
            sa.select(sa.func.count())
            .select_from(Membership)
            .where(Membership.org_id == org_id, Membership.role == OrgRole.OWNER)
        )
        return int((await self._session.execute(stmt)).scalar_one())

    async def update_member_role(
        self,
        *,
        org_id: uuid.UUID,
        target_user_id: uuid.UUID,
        new_role: OrgRole,
        actor: User,
        actor_role: OrgRole,
        request_id: str | None = None,
        ip_address: str | None = None,
    ) -> OrgMemberResponse:
        row = (
            await self._session.execute(
                sa.select(Membership, User)
                .join(User, User.id == Membership.user_id)
                .where(Membership.org_id == org_id, Membership.user_id == target_user_id)
            )
        ).one_or_none()
        if row is None:
            raise AppError(
                code="MEMBER_NOT_FOUND",
                message="Organization member not found",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        membership, target_user = row
        if not can_manage_member(actor_role, membership.role, new_role):
            raise AppError(
                code="FORBIDDEN_ROLE_CHANGE",
                message="You cannot modify this member or assign this role",
                status_code=status.HTTP_403_FORBIDDEN,
            )
        if (
            membership.role == OrgRole.OWNER
            and new_role != OrgRole.OWNER
            and await self._count_owners(org_id) <= 1
        ):
            raise AppError(
                code="LAST_OWNER_PROTECTED",
                message="Cannot demote the last organization owner",
                status_code=status.HTTP_409_CONFLICT,
            )

        previous_role = membership.role
        membership.role = new_role
        await self._session.flush()
        await self._audit.record(
            action="member.role_changed",
            resource_type="membership",
            resource_id=membership.id,
            org_id=org_id,
            actor_user_id=actor.id,
            request_id=request_id,
            ip_address=ip_address,
            details={
                "target_user_id": str(target_user_id),
                "from_role": previous_role.value,
                "to_role": new_role.value,
            },
        )
        await self._session.commit()
        return OrgMemberResponse(
            id=membership.id,
            org_id=membership.org_id,
            user_id=target_user.id,
            email=target_user.email,
            full_name=target_user.full_name,
            role=membership.role,
            created_at=membership.created_at,
            updated_at=membership.updated_at,
        )

    async def remove_member(
        self,
        *,
        org_id: uuid.UUID,
        target_user_id: uuid.UUID,
        actor: User,
        actor_role: OrgRole,
        request_id: str | None = None,
        ip_address: str | None = None,
    ) -> None:
        membership = (
            await self._session.execute(
                sa.select(Membership).where(
                    Membership.org_id == org_id,
                    Membership.user_id == target_user_id,
                )
            )
        ).scalar_one_or_none()
        if membership is None:
            raise AppError(
                code="MEMBER_NOT_FOUND",
                message="Organization member not found",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        if not can_manage_member(actor_role, membership.role):
            raise AppError(
                code="FORBIDDEN_MEMBER_REMOVE",
                message="You cannot remove this member",
                status_code=status.HTTP_403_FORBIDDEN,
            )
        if membership.role == OrgRole.OWNER and await self._count_owners(org_id) <= 1:
            raise AppError(
                code="LAST_OWNER_PROTECTED",
                message="Cannot remove the last organization owner",
                status_code=status.HTTP_409_CONFLICT,
            )

        removed_role = membership.role
        removed_id = membership.id
        await self._session.delete(membership)
        await self._audit.record(
            action="member.removed",
            resource_type="membership",
            resource_id=removed_id,
            org_id=org_id,
            actor_user_id=actor.id,
            request_id=request_id,
            ip_address=ip_address,
            details={"target_user_id": str(target_user_id), "role": removed_role.value},
        )
        await self._session.commit()

    async def get_policy(self, org_id: uuid.UUID) -> OrgPolicy:
        policy = (
            await self._session.execute(sa.select(OrgPolicy).where(OrgPolicy.org_id == org_id))
        ).scalar_one_or_none()
        if policy is None:
            policy = OrgPolicy(org_id=org_id)
            self._session.add(policy)
            await self._session.flush()
        return policy

    async def update_policy(
        self,
        *,
        org_id: uuid.UUID,
        updates: dict[str, object],
        actor: User,
        request_id: str | None = None,
        ip_address: str | None = None,
    ) -> OrgPolicy:
        policy = await self.get_policy(org_id)
        for field_name, value in updates.items():
            setattr(policy, field_name, value)
        await self._session.flush()
        await self._audit.record(
            action="policy.updated",
            resource_type="org_policy",
            resource_id=policy.id,
            org_id=org_id,
            actor_user_id=actor.id,
            request_id=request_id,
            ip_address=ip_address,
            details={"fields": sorted(updates.keys())},
        )
        await self._session.commit()
        return policy
