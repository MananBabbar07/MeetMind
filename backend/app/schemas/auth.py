import uuid

from pydantic import BaseModel, EmailStr, Field

from app.db.models.org import OrgRole
from app.schemas.common import TimestampedModel


class RegisterRequest(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=1, max_length=200)
    password: str = Field(min_length=10, max_length=128)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class RefreshRequest(BaseModel):
    refresh_token: str = Field(min_length=1)


class LogoutRequest(BaseModel):
    refresh_token: str | None = None


class TokenPairResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int


class UserResponse(TimestampedModel):
    id: uuid.UUID
    email: EmailStr
    full_name: str
    is_active: bool


class MembershipSummary(BaseModel):
    org_id: uuid.UUID
    org_name: str
    org_slug: str
    role: OrgRole


class AuthResponse(BaseModel):
    user: UserResponse
    tokens: TokenPairResponse


class MeResponse(BaseModel):
    user: UserResponse
    memberships: list[MembershipSummary]
