from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.authz.dependencies import OrgAccessContext, require_org_permission
from app.authz.permissions import OrgPermission
from app.db.session import get_db_session
from app.schemas.audit import AuditLogListResponse, AuditLogResponse
from app.schemas.common import PageMeta
from app.services.audit import AuditService

router = APIRouter(prefix="/orgs/{org_id}/audit-logs", tags=["audit"])


@router.get("", response_model=AuditLogListResponse)
async def list_audit_logs(
    action: str | None = Query(default=None),
    resource_type: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    ctx: OrgAccessContext = Depends(require_org_permission(OrgPermission.AUDIT_READ)),
    session: AsyncSession = Depends(get_db_session),
) -> AuditLogListResponse:
    service = AuditService(session)
    rows, total = await service.list_for_org(
        ctx.org_id,
        action=action,
        resource_type=resource_type,
        limit=limit,
        offset=offset,
    )
    return AuditLogListResponse(
        items=[AuditLogResponse.model_validate(row) for row in rows],
        page=PageMeta(total=total, limit=limit, offset=offset),
    )
