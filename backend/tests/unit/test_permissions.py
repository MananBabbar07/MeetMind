import pytest

from app.authz.permissions import (
    MEETING_ROLE_PERMISSIONS,
    ORG_ROLE_PERMISSIONS,
    MeetingPermission,
    OrgPermission,
)
from app.authz.policies import (
    can_assign_org_role,
    can_grant_meeting_role,
    can_manage_member,
    has_meeting_permission,
    has_org_permission,
    resolve_meeting_permissions,
)
from app.db.models.meeting import MeetingRole
from app.db.models.org import OrgRole


def test_owner_has_all_org_permissions() -> None:
    assert ORG_ROLE_PERMISSIONS[OrgRole.OWNER] == frozenset(OrgPermission)


@pytest.mark.parametrize(
    ("role", "permission", "expected"),
    [
        (OrgRole.ADMIN, OrgPermission.ORG_UPDATE, False),
        (OrgRole.ADMIN, OrgPermission.QUOTA_UPDATE, False),
        (OrgRole.ADMIN, OrgPermission.AUDIT_READ, True),
        (OrgRole.ADMIN, OrgPermission.POLICY_UPDATE, True),
        (OrgRole.ADMIN, OrgPermission.MEMBER_INVITE, True),
        (OrgRole.MEMBER, OrgPermission.MEETING_CREATE, True),
        (OrgRole.MEMBER, OrgPermission.POLICY_READ, True),
        (OrgRole.MEMBER, OrgPermission.MEMBER_INVITE, False),
        (OrgRole.MEMBER, OrgPermission.AUDIT_READ, False),
        (OrgRole.GUEST, OrgPermission.ORG_READ, True),
        (OrgRole.GUEST, OrgPermission.MEETING_CREATE, False),
        (OrgRole.GUEST, OrgPermission.MEMBER_READ, False),
    ],
)
def test_org_permission_matrix(role: OrgRole, permission: OrgPermission, expected: bool) -> None:
    assert has_org_permission(role, permission) is expected


def test_meeting_permission_layering() -> None:
    for org_role in (OrgRole.OWNER, OrgRole.ADMIN):
        assert resolve_meeting_permissions(org_role, None) == frozenset(MeetingPermission)
        assert has_meeting_permission(org_role, MeetingRole.VIEWER, MeetingPermission.DELETE)

    assert resolve_meeting_permissions(OrgRole.MEMBER, None) == frozenset()
    assert resolve_meeting_permissions(OrgRole.GUEST, None) == frozenset()
    assert (
        resolve_meeting_permissions(OrgRole.MEMBER, MeetingRole.EDITOR)
        == MEETING_ROLE_PERMISSIONS[MeetingRole.EDITOR]
    )
    assert has_meeting_permission(OrgRole.GUEST, MeetingRole.VIEWER, MeetingPermission.VIEW)
    assert not has_meeting_permission(OrgRole.GUEST, MeetingRole.VIEWER, MeetingPermission.EDIT)


def test_role_assignment_and_member_management_hierarchy() -> None:
    assert can_assign_org_role(OrgRole.OWNER, OrgRole.OWNER) is True
    assert can_assign_org_role(OrgRole.ADMIN, OrgRole.MEMBER) is True
    assert can_assign_org_role(OrgRole.ADMIN, OrgRole.GUEST) is True
    assert can_assign_org_role(OrgRole.ADMIN, OrgRole.ADMIN) is False
    assert can_assign_org_role(OrgRole.ADMIN, OrgRole.OWNER) is False
    assert can_assign_org_role(OrgRole.MEMBER, OrgRole.GUEST) is False

    assert can_manage_member(OrgRole.OWNER, OrgRole.OWNER, OrgRole.ADMIN) is True
    assert can_manage_member(OrgRole.ADMIN, OrgRole.OWNER, OrgRole.MEMBER) is False
    assert can_manage_member(OrgRole.ADMIN, OrgRole.ADMIN, OrgRole.MEMBER) is False
    assert can_manage_member(OrgRole.ADMIN, OrgRole.MEMBER, OrgRole.ADMIN) is False
    assert can_manage_member(OrgRole.ADMIN, OrgRole.MEMBER, OrgRole.GUEST) is True
    assert can_manage_member(OrgRole.MEMBER, OrgRole.GUEST, None) is False


def test_guest_cannot_be_granted_meeting_owner() -> None:
    assert can_grant_meeting_role(OrgRole.GUEST, MeetingRole.OWNER) is False
    assert can_grant_meeting_role(OrgRole.GUEST, MeetingRole.EDITOR) is True
    assert can_grant_meeting_role(OrgRole.GUEST, MeetingRole.VIEWER) is True
    assert can_grant_meeting_role(OrgRole.MEMBER, MeetingRole.OWNER) is True
