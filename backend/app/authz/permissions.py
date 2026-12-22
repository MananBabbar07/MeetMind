import enum

from app.db.models.meeting import MeetingRole
from app.db.models.org import OrgRole


class OrgPermission(enum.StrEnum):
    ORG_READ = "org:read"
    ORG_UPDATE = "org:update"
    MEMBER_READ = "member:read"
    MEMBER_INVITE = "member:invite"
    MEMBER_ROLE_UPDATE = "member:role:update"
    MEMBER_REMOVE = "member:remove"
    MEETING_CREATE = "meeting:create"
    MEETING_ADMIN_ALL = "meeting:admin_all"
    POLICY_READ = "policy:read"
    POLICY_UPDATE = "policy:update"
    QUOTA_READ = "quota:read"
    QUOTA_UPDATE = "quota:update"
    AUDIT_READ = "audit:read"


class MeetingPermission(enum.StrEnum):
    VIEW = "meeting:view"
    EDIT = "meeting:edit"
    DELETE = "meeting:delete"
    SHARE = "meeting:share"


ORG_ROLE_RANK: dict[OrgRole, int] = {
    OrgRole.GUEST: 0,
    OrgRole.MEMBER: 1,
    OrgRole.ADMIN: 2,
    OrgRole.OWNER: 3,
}

ORG_ROLE_PERMISSIONS: dict[OrgRole, frozenset[OrgPermission]] = {
    OrgRole.OWNER: frozenset(OrgPermission),
    OrgRole.ADMIN: frozenset(
        {
            OrgPermission.ORG_READ,
            OrgPermission.MEMBER_READ,
            OrgPermission.MEMBER_INVITE,
            OrgPermission.MEMBER_ROLE_UPDATE,
            OrgPermission.MEMBER_REMOVE,
            OrgPermission.MEETING_CREATE,
            OrgPermission.MEETING_ADMIN_ALL,
            OrgPermission.POLICY_READ,
            OrgPermission.POLICY_UPDATE,
            OrgPermission.QUOTA_READ,
            OrgPermission.AUDIT_READ,
        }
    ),
    OrgRole.MEMBER: frozenset(
        {
            OrgPermission.ORG_READ,
            OrgPermission.MEMBER_READ,
            OrgPermission.MEETING_CREATE,
            OrgPermission.POLICY_READ,
        }
    ),
    OrgRole.GUEST: frozenset(
        {
            OrgPermission.ORG_READ,
        }
    ),
}

MEETING_ROLE_PERMISSIONS: dict[MeetingRole, frozenset[MeetingPermission]] = {
    MeetingRole.OWNER: frozenset(MeetingPermission),
    MeetingRole.EDITOR: frozenset({MeetingPermission.VIEW, MeetingPermission.EDIT}),
    MeetingRole.VIEWER: frozenset({MeetingPermission.VIEW}),
}
