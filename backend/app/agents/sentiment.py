from typing import Literal

from pydantic import BaseModel, Field

from app.agents.chunking import AgentSegment, chunk_agent_segments, format_segments_block
from app.agents.prompt_loader import load_prompt
from app.llm.interface import (
    LLMCompletionRequest,
    LLMCompletionResponse,
    LLMMessage,
    LLMProvider,
    complete_structured,
)

SentimentLabel = Literal["positive", "neutral", "negative"]


class SegmentSentiment(BaseModel):
    segment_id: str
    label: SentimentLabel
    score: float = Field(ge=-1.0, le=1.0)


class SentimentOutput(BaseModel):
    overall_label: SentimentLabel
    overall_score: float = Field(ge=-1.0, le=1.0)
    segments: list[SegmentSentiment] = Field(default_factory=list)


async def run_sentiment_agent(
    provider: LLMProvider,
    segments: list[AgentSegment],
) -> tuple[SentimentOutput, str, list[LLMCompletionResponse]]:
    system_prompt, prompt_version = load_prompt("sentiment", "v1")
    responses: list[LLMCompletionResponse] = []
    if not segments:
        return (
            SentimentOutput(overall_label="neutral", overall_score=0.0, segments=[]),
            prompt_version,
            responses,
        )

    per_segment: dict[str, SegmentSentiment] = {}
    for chunk in chunk_agent_segments(segments):
        request = LLMCompletionRequest(
            messages=[
                LLMMessage(role="system", content=system_prompt),
                LLMMessage(role="user", content=format_segments_block(chunk)),
            ],
            agent_name="sentiment",
        )
        output, resp = await complete_structured(provider, request, SentimentOutput)
        responses.append(resp)
        for seg_score in output.segments:
            per_segment[seg_score.segment_id] = seg_score

    scores = [entry.score for entry in per_segment.values()]
    overall_score = round(sum(scores) / len(scores), 3) if scores else 0.0
    overall_label: SentimentLabel = (
        "positive" if overall_score > 0.15 else ("negative" if overall_score < -0.15 else "neutral")
    )
    return (
        SentimentOutput(
            overall_label=overall_label,
            overall_score=overall_score,
            segments=list(per_segment.values()),
        ),
        prompt_version,
        responses,
    )
