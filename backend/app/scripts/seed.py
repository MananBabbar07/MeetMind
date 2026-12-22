import asyncio

import sqlalchemy as sa
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings, get_settings
from app.db.models.meeting import Meeting, MeetingPermissionGrant, MeetingRole, MeetingStatus
from app.db.models.org import Membership, Organization, OrgRole
from app.db.models.policy import OrgPolicy
from app.db.models.quota import OrgQuota
from app.db.models.user import User
from app.db.session import dispose_engine, get_session_factory
from app.logging import configure_logging, get_logger
from app.security.passwords import hash_password

logger = get_logger(__name__)

DEMO_USERS: list[tuple[str, str, OrgRole]] = [
    ("owner@meetmind.example.com", "Olivia Owner", OrgRole.OWNER),
    ("admin@meetmind.example.com", "Alex Admin", OrgRole.ADMIN),
    ("member@meetmind.example.com", "Maya Member", OrgRole.MEMBER),
    ("guest@meetmind.example.com", "Gavin Guest", OrgRole.GUEST),
]


async def _ensure_user(
    session: AsyncSession,
    email: str,
    full_name: str,
    password: str,
) -> User:
    user = (await session.execute(sa.select(User).where(User.email == email))).scalar_one_or_none()
    if user is None:
        user = User(
            email=email,
            full_name=full_name,
            password_hash=hash_password(password),
        )
        session.add(user)
        await session.flush()
    return user


async def seed_demo_data(settings: Settings) -> None:
    factory = get_session_factory()
    async with factory() as session:
        users_by_role: dict[OrgRole, User] = {}
        for email, full_name, role in DEMO_USERS:
            users_by_role[role] = await _ensure_user(
                session,
                email=email,
                full_name=full_name,
                password=settings.seed_default_password,
            )

        owner = users_by_role[OrgRole.OWNER]
        org = (
            await session.execute(
                sa.select(Organization).where(Organization.slug == settings.seed_org_slug)
            )
        ).scalar_one_or_none()
        if org is None:
            org = Organization(
                name=settings.seed_org_name,
                slug=settings.seed_org_slug,
                created_by=owner.id,
            )
            session.add(org)
            await session.flush()

        for role, user in users_by_role.items():
            membership = (
                await session.execute(
                    sa.select(Membership).where(
                        Membership.org_id == org.id,
                        Membership.user_id == user.id,
                    )
                )
            ).scalar_one_or_none()
            if membership is None:
                session.add(Membership(org_id=org.id, user_id=user.id, role=role))

        policy = (
            await session.execute(sa.select(OrgPolicy).where(OrgPolicy.org_id == org.id))
        ).scalar_one_or_none()
        if policy is None:
            session.add(OrgPolicy(org_id=org.id))

        quota = (
            await session.execute(sa.select(OrgQuota).where(OrgQuota.org_id == org.id))
        ).scalar_one_or_none()
        if quota is None:
            session.add(
                OrgQuota(
                    org_id=org.id,
                    max_meeting_minutes=settings.default_org_max_meeting_minutes,
                    max_storage_bytes=settings.default_org_max_storage_bytes,
                    max_requests=settings.default_org_max_requests,
                )
            )

        meeting = (
            await session.execute(
                sa.select(Meeting).where(
                    Meeting.org_id == org.id,
                    Meeting.title == "Phase 1 Kickoff",
                )
            )
        ).scalar_one_or_none()
        if meeting is None:
            meeting = Meeting(
                org_id=org.id,
                created_by=owner.id,
                title="Phase 1 Kickoff",
                description="Initial architecture alignment meeting.",
                status=MeetingStatus.CREATED,
                consent_recorded=True,
            )
            session.add(meeting)
            await session.flush()

            grants = [
                (owner.id, MeetingRole.OWNER),
                (users_by_role[OrgRole.MEMBER].id, MeetingRole.EDITOR),
                (users_by_role[OrgRole.GUEST].id, MeetingRole.VIEWER),
            ]
            for user_id, m_role in grants:
                session.add(
                    MeetingPermissionGrant(
                        meeting_id=meeting.id,
                        user_id=user_id,
                        role=m_role,
                        granted_by=owner.id,
                    )
                )

        await session.commit()
        logger.info("seed_completed", org_slug=org.slug, users=len(users_by_role))


async def _main() -> None:
    settings = get_settings()
    configure_logging(settings.log_level)
    try:
        await seed_demo_data(settings)
    finally:
        await dispose_engine()


if __name__ == "__main__":
    asyncio.run(_main())
