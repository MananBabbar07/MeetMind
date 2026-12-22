from pydantic import BaseModel, Field

from app.agents.chunking import (
    AgentSegment,
    chunk_agent_segments,
    deduplicate_texts,
    format_segments_block,
)
from app.agents.prompt_loader import load_prompt
from app.guardrails.citations import CitationBounds, validate_citation
from app.llm.interface import (
    LLMCompletionRequest,
    LLMCompletionResponse,
    LLMMessage,
    LLMProvider,
    complete_structured,
)


class ExtractedDecision(BaseModel):
    text: str = Field(min_length=1)
    rationale: str | None = None
    segment_ids: list[str]
    timestamp_start_ms: int = Field(ge=0)
    timestamp_end_ms: int = Field(ge=0)
    source_quote: str = Field(min_length=1)


class DecisionBatch(BaseModel):
    items: list[ExtractedDecision] = Field(default_factory=list)


async def run_decisions_agent(
    provider: LLMProvider,
    segments: list[AgentSegment],
    meeting_duration_ms: int,
) -> tuple[list[ExtractedDecision], list[str], str, list[LLMCompletionResponse]]:
    system_prompt, prompt_version = load_prompt("decision", "v1")
    valid_segments = {
        seg.segment_id: CitationBounds(start_ms=seg.start_ms, end_ms=seg.end_ms) for seg in segments
    }
    responses: list[LLMCompletionResponse] = []
    accepted: list[ExtractedDecision] = []
    rejected_reasons: list[str] = []

    for chunk in chunk_agent_segments(segments):
        request = LLMCompletionRequest(
            messages=[
                LLMMessage(role="system", content=system_prompt),
                LLMMessage(role="user", content=format_segments_block(chunk)),
            ],
            agent_name="decision",
        )
        batch, resp = await complete_structured(provider, request, DecisionBatch)
        responses.append(resp)
        for item in batch.items:
            check = validate_citation(
                segment_ids=item.segment_ids,
                timestamp_start_ms=item.timestamp_start_ms,
                timestamp_end_ms=item.timestamp_end_ms,
                valid_segments=valid_segments,
                meeting_duration_ms=meeting_duration_ms,
            )
            if check.valid:
                accepted.append(item)
            else:
                rejected_reasons.append(check.reason or "invalid_citation")

    deduped = deduplicate_texts(accepted, key_fn=lambda item: item.text)
    return deduped, rejected_reasons, prompt_version, responses
