from app.authz.permissions import (
    MEETING_ROLE_PERMISSIONS,
    ORG_ROLE_PERMISSIONS,
    ORG_ROLE_RANK,
    MeetingPermission,
    OrgPermission,
)
from app.db.models.meeting import MeetingRole
from app.db.models.org import OrgRole


def has_org_permission(role: OrgRole, permission: OrgPermission) -> bool:
    return permission in ORG_ROLE_PERMISSIONS[role]


def resolve_meeting_permissions(
    org_role: OrgRole,
    grant_role: MeetingRole | None,
) -> frozenset[MeetingPermission]:
    if has_org_permission(org_role, OrgPermission.MEETING_ADMIN_ALL):
        return frozenset(MeetingPermission)
    if grant_role is None:
        return frozenset()
    return MEETING_ROLE_PERMISSIONS[grant_role]


def has_meeting_permission(
    org_role: OrgRole,
    grant_role: MeetingRole | None,
    permission: MeetingPermission,
) -> bool:
    return permission in resolve_meeting_permissions(org_role, grant_role)


def can_assign_org_role(actor_role: OrgRole, target_role: OrgRole) -> bool:
    if actor_role == OrgRole.OWNER:
        return True
    if actor_role == OrgRole.ADMIN:
        return ORG_ROLE_RANK[target_role] < ORG_ROLE_RANK[OrgRole.ADMIN]
    return False


def can_manage_member(
    actor_role: OrgRole,
    target_current_role: OrgRole,
    new_role: OrgRole | None = None,
) -> bool:
    if actor_role == OrgRole.OWNER:
        return True
    if actor_role == OrgRole.ADMIN:
        if ORG_ROLE_RANK[target_current_role] >= ORG_ROLE_RANK[OrgRole.ADMIN]:
            return False
        if new_role is not None and ORG_ROLE_RANK[new_role] >= ORG_ROLE_RANK[OrgRole.ADMIN]:
            return False
        return True
    return False


def can_grant_meeting_role(target_org_role: OrgRole, meeting_role: MeetingRole) -> bool:
    if target_org_role == OrgRole.GUEST and meeting_role == MeetingRole.OWNER:
        return False
    return True
