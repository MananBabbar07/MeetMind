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


class SummaryOutput(BaseModel):
    summary: str
    key_points: list[str] = Field(default_factory=list)


async def run_summarizer(
    provider: LLMProvider,
    segments: list[AgentSegment],
) -> tuple[SummaryOutput, str, list[LLMCompletionResponse]]:
    system_prompt, prompt_version = load_prompt("summarizer", "v1")
    chunks = chunk_agent_segments(segments)
    responses: list[LLMCompletionResponse] = []
    if not chunks:
        return (
            SummaryOutput(summary="No eligible transcript content.", key_points=[]),
            (prompt_version),
            responses,
        )

    partials: list[SummaryOutput] = []
    for chunk in chunks:
        request = LLMCompletionRequest(
            messages=[
                LLMMessage(role="system", content=system_prompt),
                LLMMessage(role="user", content=format_segments_block(chunk)),
            ],
            agent_name="summarizer",
        )
        output, resp = await complete_structured(provider, request, SummaryOutput)
        partials.append(output)
        responses.append(resp)

    if len(partials) == 1:
        return partials[0], prompt_version, responses

    combined_lines = [
        f"[seg=chunk-{idx} start=0 end=0 speaker=summary] {part.summary}"
        for idx, part in enumerate(partials)
    ]
    reduce_req = LLMCompletionRequest(
        messages=[
            LLMMessage(role="system", content=system_prompt),
            LLMMessage(role="user", content="\n".join(combined_lines)),
        ],
        agent_name="summarizer",
    )
    reduced, reduce_resp = await complete_structured(provider, reduce_req, SummaryOutput)
    responses.append(reduce_resp)
    return reduced, prompt_version, responses
