import uuid
from datetime import UTC, datetime
from typing import Any, Literal

import sqlalchemy as sa
from fastapi import status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.meeting import Meeting, MeetingStatus
from app.db.models.pipeline import (
    ActionItem,
    Decision,
    ExtractedItemStatus,
    HumanLabel,
    HumanVerdict,
    ItemRevision,
    JudgeVerdict,
    OpenQuestion,
)
from app.db.models.policy import OrgPolicy
from app.db.models.user import User
from app.embeddings.interface import Embedder
from app.embeddings.service import EmbeddingService
from app.errors import AppError
from app.metrics.kappa import KappaResult, cohens_kappa
from app.services.audit import AuditService

ItemType = Literal["action_item", "decision", "open_question"]
ExtractedModel = ActionItem | Decision | OpenQuestion


def _item_snapshot(item: ExtractedModel) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "text": item.text,
        "status": item.status.value,
        "source_quote": item.source_quote,
        "timestamp_start_ms": item.timestamp_start_ms,
        "timestamp_end_ms": item.timestamp_end_ms,
        "revision": item.revision,
    }
    if isinstance(item, ActionItem):
        payload["assignee_name"] = item.assignee_name
        payload["due_date"] = item.due_date.isoformat() if item.due_date else None
    elif isinstance(item, Decision):
        payload["rationale"] = item.rationale
    return payload


class ReviewService:
    def __init__(self, session: AsyncSession, embedder: Embedder) -> None:
        self._session = session
        self._embedder = embedder
        self._audit = AuditService(session)

    async def _get_item(
        self,
        meeting: Meeting,
        item_type: ItemType,
        item_id: uuid.UUID,
    ) -> ExtractedModel:
        item: ExtractedModel | None
        if item_type == "action_item":
            item = (
                await self._session.execute(
                    sa.select(ActionItem).where(
                        ActionItem.id == item_id,
                        ActionItem.meeting_id == meeting.id,
                        ActionItem.org_id == meeting.org_id,
                    )
                )
            ).scalar_one_or_none()
        elif item_type == "decision":
            item = (
                await self._session.execute(
                    sa.select(Decision).where(
                        Decision.id == item_id,
                        Decision.meeting_id == meeting.id,
                        Decision.org_id == meeting.org_id,
                    )
                )
            ).scalar_one_or_none()
        else:
            item = (
                await self._session.execute(
                    sa.select(OpenQuestion).where(
                        OpenQuestion.id == item_id,
                        OpenQuestion.meeting_id == meeting.id,
                        OpenQuestion.org_id == meeting.org_id,
                    )
                )
            ).scalar_one_or_none()
        if item is None:
            raise AppError(
                code="ITEM_NOT_FOUND",
                message="Extracted item not found",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        return item

    async def _get_threshold(self, org_id: uuid.UUID) -> float:
        policy = (
            await self._session.execute(sa.select(OrgPolicy).where(OrgPolicy.org_id == org_id))
        ).scalar_one_or_none()
        return policy.judge_threshold if policy is not None else 0.7

    async def _record_label(
        self,
        *,
        meeting: Meeting,
        item_type: ItemType,
        item: ExtractedModel,
        human_verdict: HumanVerdict,
        actor: User,
    ) -> None:
        threshold = await self._get_threshold(meeting.org_id)
        judge_verdict = (
            JudgeVerdict.PASS
            if item.judge_score is not None and item.judge_score >= threshold
            else JudgeVerdict.FAIL
        )
        self._session.add(
            HumanLabel(
                org_id=meeting.org_id,
                meeting_id=meeting.id,
                item_type=item_type,
                item_id=item.id,
                judge_verdict=judge_verdict,
                judge_score=item.judge_score,
                human_verdict=human_verdict,
                labeled_by=actor.id,
            )
        )

    async def approve_item(
        self,
        *,
        meeting: Meeting,
        item_type: ItemType,
        item_id: uuid.UUID,
        actor: User,
        request_id: str | None = None,
    ) -> ExtractedModel:
        item = await self._get_item(meeting, item_type, item_id)
        if item.is_finalized:
            raise AppError(
                code="ITEM_FINALIZED_IMMUTABLE",
                message="Finalized items can only change via a new edit revision",
                status_code=status.HTTP_409_CONFLICT,
            )
        item.status = ExtractedItemStatus.APPROVED
        item.needs_review = False
        item.reviewed_by = actor.id
        item.reviewed_at = datetime.now(UTC)
        await self._record_label(
            meeting=meeting,
            item_type=item_type,
            item=item,
            human_verdict=HumanVerdict.APPROVED,
            actor=actor,
        )
        await self._audit.record(
            action="item.approved",
            resource_type=item_type,
            resource_id=item.id,
            org_id=meeting.org_id,
            actor_user_id=actor.id,
            request_id=request_id,
            details={"meeting_id": str(meeting.id)},
        )
        await self._session.commit()
        return item

    async def reject_item(
        self,
        *,
        meeting: Meeting,
        item_type: ItemType,
        item_id: uuid.UUID,
        actor: User,
        reason: str | None = None,
        request_id: str | None = None,
    ) -> ExtractedModel:
        item = await self._get_item(meeting, item_type, item_id)
        if item.is_finalized:
            raise AppError(
                code="ITEM_FINALIZED_IMMUTABLE",
                message="Finalized items can only change via a new edit revision",
                status_code=status.HTTP_409_CONFLICT,
            )
        item.status = ExtractedItemStatus.REJECTED
        item.needs_review = False
        item.reviewed_by = actor.id
        item.reviewed_at = datetime.now(UTC)
        await self._record_label(
            meeting=meeting,
            item_type=item_type,
            item=item,
            human_verdict=HumanVerdict.REJECTED,
            actor=actor,
        )
        await self._audit.record(
            action="item.rejected",
            resource_type=item_type,
            resource_id=item.id,
            org_id=meeting.org_id,
            actor_user_id=actor.id,
            request_id=request_id,
            details={"meeting_id": str(meeting.id), "reason": reason},
        )
        await self._session.commit()
        return item

    async def edit_item(
        self,
        *,
        meeting: Meeting,
        item_type: ItemType,
        item_id: uuid.UUID,
        updates: dict[str, Any],
        actor: User,
        reason: str | None = None,
        request_id: str | None = None,
    ) -> ExtractedModel:
        item = await self._get_item(meeting, item_type, item_id)
        previous = _item_snapshot(item)
        if "text" in updates and isinstance(updates["text"], str):
            item.text = updates["text"].strip()
        if isinstance(item, ActionItem):
            if "assignee_name" in updates:
                item.assignee_name = updates["assignee_name"]
            if "due_date" in updates:
                item.due_date = updates["due_date"]
        elif isinstance(item, Decision) and "rationale" in updates:
            item.rationale = updates["rationale"]
        item.revision += 1
        item.reviewed_by = actor.id
        item.reviewed_at = datetime.now(UTC)
        updated_snapshot = _item_snapshot(item)

        self._session.add(
            ItemRevision(
                org_id=meeting.org_id,
                meeting_id=meeting.id,
                item_type=item_type,
                item_id=item.id,
                revision=item.revision,
                previous_payload=previous,
                new_payload=updated_snapshot,
                edited_by=actor.id,
                reason=reason,
            )
        )
        if item.is_finalized or meeting.status == MeetingStatus.FINALIZED:
            embed_service = EmbeddingService(self._session, self._embedder)
            await embed_service.reembed_item(
                org_id=meeting.org_id,
                meeting_id=meeting.id,
                source_type=item_type,
                source_id=item.id,
                transcript_segment_id=item.transcript_segment_id,
                content=item.text,
                start_ms=item.timestamp_start_ms,
                end_ms=item.timestamp_end_ms,
            )
        await self._audit.record(
            action="item.edited",
            resource_type=item_type,
            resource_id=item.id,
            org_id=meeting.org_id,
            actor_user_id=actor.id,
            request_id=request_id,
            details={"meeting_id": str(meeting.id), "revision": item.revision, "reason": reason},
        )
        await self._session.commit()
        return item

    async def bulk_approve(
        self,
        *,
        meeting: Meeting,
        actor: User,
        item_types: list[ItemType] | None = None,
        request_id: str | None = None,
    ) -> int:
        targets: list[ItemType] = item_types or ["action_item", "decision", "open_question"]
        approved_count = 0
        for item_type in targets:
            rows: list[ExtractedModel]
            if item_type == "action_item":
                rows = list(
                    (
                        await self._session.execute(
                            sa.select(ActionItem).where(
                                ActionItem.meeting_id == meeting.id,
                                ActionItem.status == ExtractedItemStatus.DRAFT,
                                ActionItem.is_finalized.is_(False),
                            )
                        )
                    )
                    .scalars()
                    .all()
                )
            elif item_type == "decision":
                rows = list(
                    (
                        await self._session.execute(
                            sa.select(Decision).where(
                                Decision.meeting_id == meeting.id,
                                Decision.status == ExtractedItemStatus.DRAFT,
                                Decision.is_finalized.is_(False),
                            )
                        )
                    )
                    .scalars()
                    .all()
                )
            else:
                rows = list(
                    (
                        await self._session.execute(
                            sa.select(OpenQuestion).where(
                                OpenQuestion.meeting_id == meeting.id,
                                OpenQuestion.status == ExtractedItemStatus.DRAFT,
                                OpenQuestion.is_finalized.is_(False),
                            )
                        )
                    )
                    .scalars()
                    .all()
                )
            for item in rows:
                item.status = ExtractedItemStatus.APPROVED
                item.needs_review = False
                item.reviewed_by = actor.id
                item.reviewed_at = datetime.now(UTC)
                await self._record_label(
                    meeting=meeting,
                    item_type=item_type,
                    item=item,
                    human_verdict=HumanVerdict.APPROVED,
                    actor=actor,
                )
                approved_count += 1
        await self._audit.record(
            action="item.bulk_approved",
            resource_type="meeting",
            resource_id=meeting.id,
            org_id=meeting.org_id,
            actor_user_id=actor.id,
            request_id=request_id,
            details={"approved_count": approved_count, "item_types": list(targets)},
        )
        await self._session.commit()
        return approved_count

    async def list_revisions(
        self,
        meeting_id: uuid.UUID,
        item_type: ItemType,
        item_id: uuid.UUID,
    ) -> list[ItemRevision]:
        stmt = (
            sa.select(ItemRevision)
            .where(
                ItemRevision.meeting_id == meeting_id,
                ItemRevision.item_type == item_type,
                ItemRevision.item_id == item_id,
            )
            .order_by(ItemRevision.revision.asc())
        )
        return list((await self._session.execute(stmt)).scalars().all())

    async def compute_kappa_for_org(
        self,
        org_id: uuid.UUID,
        item_type: str | None = None,
    ) -> KappaResult:
        filters = [HumanLabel.org_id == org_id]
        if item_type is not None:
            filters.append(HumanLabel.item_type == item_type)
        stmt = sa.select(HumanLabel.judge_verdict, HumanLabel.human_verdict).where(*filters)
        rows = (await self._session.execute(stmt)).all()
        pairs: list[tuple[str, str]] = []
        for judge_v, human_v in rows:
            j_bin = "positive" if judge_v == JudgeVerdict.PASS else "negative"
            h_bin = "positive" if human_v == HumanVerdict.APPROVED else "negative"
            pairs.append((j_bin, h_bin))
        return cohens_kappa(pairs)
