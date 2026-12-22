import uuid

from pydantic import BaseModel, Field

from app.schemas.common import TimestampedModel


class OrgPolicyUpdateRequest(BaseModel):
    pii_redaction_enabled: bool | None = None
    redacted_entity_types: list[str] | None = None
    require_approval_agents: list[str] | None = None
    judge_enabled: bool | None = None
    live_confidence_threshold: float | None = Field(default=None, ge=0.0, le=1.0)
    consent_required: bool | None = None
    retention_days: int | None = Field(default=None, ge=1, le=3650)


class OrgPolicyResponse(TimestampedModel):
    org_id: uuid.UUID
    pii_redaction_enabled: bool
    redacted_entity_types: list[str]
    require_approval_agents: list[str]
    judge_enabled: bool
    live_confidence_threshold: float
    consent_required: bool
    retention_days: int
