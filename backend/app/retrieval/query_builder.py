import uuid
from dataclasses import dataclass
from datetime import datetime
from typing import Any

import sqlalchemy as sa

from app.authz.permissions import OrgPermission
from app.authz.policies import has_org_permission
from app.db.models.meeting import Meeting, MeetingPermissionGrant, MeetingRole, MeetingStatus
from app.db.models.org import OrgRole
from app.db.models.pipeline import Embedding, TranscriptSegment


@dataclass(frozen=True, slots=True)
class RetrievalFilter:
    org_id: uuid.UUID
    user_id: uuid.UUID
    org_role: OrgRole
    include_drafts: bool = False
    meeting_ids: list[uuid.UUID] | None = None
    date_from: datetime | None = None
    date_to: datetime | None = None
    speaker: str | None = None
    source_types: list[str] | None = None


def _accessible_meeting_condition(rf: RetrievalFilter) -> sa.ColumnElement[bool]:
    if has_org_permission(rf.org_role, OrgPermission.MEETING_ADMIN_ALL):
        return sa.true()
    return sa.exists(
        sa.select(MeetingPermissionGrant.id).where(
            MeetingPermissionGrant.meeting_id == Meeting.id,
            MeetingPermissionGrant.user_id == rf.user_id,
        )
    )


def _status_condition(rf: RetrievalFilter) -> sa.ColumnElement[bool]:
    if not rf.include_drafts:
        return Meeting.status == MeetingStatus.FINALIZED

    if has_org_permission(rf.org_role, OrgPermission.MEETING_ADMIN_ALL):
        return Meeting.status.in_([MeetingStatus.FINALIZED, MeetingStatus.AWAITING_APPROVAL])

    editor_grant_exists = sa.exists(
        sa.select(MeetingPermissionGrant.id).where(
            MeetingPermissionGrant.meeting_id == Meeting.id,
            MeetingPermissionGrant.user_id == rf.user_id,
            MeetingPermissionGrant.role.in_([MeetingRole.OWNER, MeetingRole.EDITOR]),
        )
    )
    return sa.or_(
        Meeting.status == MeetingStatus.FINALIZED,
        sa.and_(Meeting.status == MeetingStatus.AWAITING_APPROVAL, editor_grant_exists),
    )


def build_base_conditions(rf: RetrievalFilter) -> list[sa.ColumnElement[bool]]:
    conditions: list[sa.ColumnElement[bool]] = [
        Embedding.org_id == rf.org_id,
        Meeting.org_id == rf.org_id,
        Meeting.transcript_purged.is_(False),
        Meeting.status != MeetingStatus.FAILED,
        sa.func.coalesce(TranscriptSegment.is_quarantined, False).is_(False),
        _accessible_meeting_condition(rf),
        _status_condition(rf),
    ]
    if rf.meeting_ids:
        conditions.append(Meeting.id.in_(rf.meeting_ids))
    if rf.date_from is not None:
        conditions.append(Meeting.created_at >= rf.date_from)
    if rf.date_to is not None:
        conditions.append(Meeting.created_at <= rf.date_to)
    if rf.speaker:
        conditions.append(Embedding.speaker_label == rf.speaker)
    if rf.source_types:
        conditions.append(Embedding.source_type.in_(rf.source_types))
    return conditions


def build_vector_search_stmt(
    rf: RetrievalFilter,
    query_vector: list[float],
    *,
    limit: int,
    max_cosine_distance: float,
) -> sa.Select[Any]:
    distance_expr = Embedding.embedding.cosine_distance(query_vector).label("vector_distance")
    conditions = [*build_base_conditions(rf), distance_expr <= max_cosine_distance]
    return (
        sa.select(Embedding, distance_expr)
        .join(Meeting, Meeting.id == Embedding.meeting_id)
        .outerjoin(TranscriptSegment, TranscriptSegment.id == Embedding.transcript_segment_id)
        .where(*conditions)
        .order_by(distance_expr.asc())
        .limit(limit)
    )


def build_fts_search_stmt(
    rf: RetrievalFilter,
    query_text: str,
    *,
    limit: int,
) -> sa.Select[Any]:
    ts_query = sa.func.websearch_to_tsquery("english", query_text)
    rank_expr = sa.func.ts_rank_cd(Embedding.search_vector, ts_query).label("fts_rank")
    fts_match = sa.literal_column("embeddings.search_vector").op("@@")(ts_query)
    conditions = [*build_base_conditions(rf), fts_match]
    return (
        sa.select(Embedding, rank_expr)
        .join(Meeting, Meeting.id == Embedding.meeting_id)
        .outerjoin(TranscriptSegment, TranscriptSegment.id == Embedding.transcript_segment_id)
        .where(*conditions)
        .order_by(rank_expr.desc())
        .limit(limit)
    )
