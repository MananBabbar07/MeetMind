import uuid
from datetime import datetime

from pydantic import BaseModel, EmailStr, Field

from app.db.models.org import OrgRole
from app.schemas.common import ORMModel, TimestampedModel


class OrgCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    slug: str = Field(min_length=2, max_length=100, pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


class OrgUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)


class OrgResponse(TimestampedModel):
    id: uuid.UUID
    name: str
    slug: str
    created_by: uuid.UUID


class OrgMemberResponse(TimestampedModel):
    id: uuid.UUID
    org_id: uuid.UUID
    user_id: uuid.UUID
    email: EmailStr
    full_name: str
    role: OrgRole


class InviteMemberRequest(BaseModel):
    email: EmailStr
    role: OrgRole = OrgRole.MEMBER


class InvitationResponse(ORMModel):
    id: uuid.UUID
    org_id: uuid.UUID
    email: EmailStr
    role: OrgRole
    expires_at: datetime
    accepted_at: datetime | None
    invite_token: str | None = None


class AcceptInvitationRequest(BaseModel):
    token: str = Field(min_length=1)


class UpdateMemberRoleRequest(BaseModel):
    role: OrgRole
