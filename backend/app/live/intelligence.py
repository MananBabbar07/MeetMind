import hashlib
from typing import Literal

from app.agents.action_items import run_action_items_agent
from app.agents.chunking import AgentSegment
from app.agents.decisions import run_decisions_agent
from app.agents.judge import run_judge
from app.agents.open_questions import run_open_questions_agent
from app.db.models.policy import OrgPolicy, PIIMode
from app.guardrails.injection import detect_injection
from app.guardrails.pii import PIIRedactor
from app.live.protocol import ItemCandidateMessage
from app.llm.interface import LLMProvider


def _candidate_key(item_type: str, text: str) -> str:
    norm = " ".join(text.lower().split())
    return hashlib.sha256(f"{item_type}:{norm}".encode()).hexdigest()[:16]


async def run_live_agent_cycle(
    *,
    llm_provider: LLMProvider,
    judge_provider: LLMProvider,
    pii_redactor: PIIRedactor,
    policy: OrgPolicy,
    captions: list[dict[str, object]],
    already_emitted: set[str],
) -> list[ItemCandidateMessage]:
    if not captions:
        return []
    effective_mode = policy.pii_mode if policy.pii_redaction_enabled else PIIMode.OFF
    existing_map: dict[str, str] = {}
    safe_segments: list[AgentSegment] = []
    max_end_ms = 0

    for idx, cap in enumerate(captions):
        raw_text = str(cap.get("text", "")).strip()
        if not raw_text:
            continue
        raw_start = cap.get("start_ms", 0)
        start_ms = raw_start if isinstance(raw_start, int) else 0
        raw_end = cap.get("end_ms", start_ms + 1000)
        end_ms = raw_end if isinstance(raw_end, int) else start_ms + 1000
        max_end_ms = max(max_end_ms, end_ms)
        inj = await detect_injection(
            raw_text,
            llm_provider=llm_provider,
            use_llm_classifier=False,
        )
        if inj.is_injection:
            continue
        redacted = pii_redactor.redact(
            raw_text,
            entity_types=list(policy.redacted_entity_types or []),
            mode=effective_mode,
            existing_mappings=existing_map,
        )
        for entry in redacted.mappings:
            existing_map[entry.placeholder] = entry.original_value
        safe_segments.append(
            AgentSegment(
                segment_id=f"live-{idx}",
                speaker_label=str(cap.get("speaker", "Others")),
                start_ms=start_ms,
                end_ms=max(start_ms + 1, end_ms),
                text=redacted.redacted_text,
            )
        )

    if not safe_segments:
        return []
    duration_ms = max(1, max_end_ms)
    actions, _, _, _ = await run_action_items_agent(llm_provider, safe_segments, duration_ms)
    decisions, _, _, _ = await run_decisions_agent(llm_provider, safe_segments, duration_ms)
    questions, _, _, _ = await run_open_questions_agent(llm_provider, safe_segments, duration_ms)

    raw_candidates: list[
        tuple[Literal["action_item", "decision", "open_question"], str, str, int, int]
    ] = []
    for a in actions:
        raw_candidates.append(
            ("action_item", a.text, a.source_quote, a.timestamp_start_ms, a.timestamp_end_ms)
        )
    for d in decisions:
        raw_candidates.append(
            ("decision", d.text, d.source_quote, d.timestamp_start_ms, d.timestamp_end_ms)
        )
    for q in questions:
        raw_candidates.append(
            ("open_question", q.text, q.source_quote, q.timestamp_start_ms, q.timestamp_end_ms)
        )

    threshold = float(policy.live_confidence_threshold)
    emitted: list[ItemCandidateMessage] = []
    for item_type, text, quote, start_ms, end_ms in raw_candidates:
        cid = _candidate_key(item_type, text)
        if cid in already_emitted:
            continue
        judge_out, _, _ = await run_judge(
            judge_provider,
            item_type=item_type,
            item_text=text,
            cited_span=quote,
        )
        score = judge_out.composite_score
        if score < threshold:
            continue
        already_emitted.add(cid)
        emitted.append(
            ItemCandidateMessage(
                candidate_id=cid,
                item_type=item_type,
                text=text,
                judge_score=score,
                timestamp_start_ms=start_ms,
                timestamp_end_ms=end_ms,
                decision_detected=(item_type == "decision"),
                advisory_only=True,
            )
        )
    return emitted
