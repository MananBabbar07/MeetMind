from pydantic import BaseModel

from app.agents.prompt_loader import load_prompt
from app.db.models.pipeline import ReviewVerdict
from app.guardrails.injection import wrap_untrusted_transcript
from app.llm.interface import (
    LLMCompletionRequest,
    LLMCompletionResponse,
    LLMMessage,
    LLMProvider,
    complete_structured,
)


class ReviewOutput(BaseModel):
    verdict: ReviewVerdict
    reason: str


async def run_reviewer(
    provider: LLMProvider,
    *,
    item_type: str,
    item_text: str,
    cited_span: str,
) -> tuple[ReviewOutput, str, LLMCompletionResponse]:
    system_prompt, prompt_version = load_prompt("reviewer", "v1")
    user_content = (
        f"Item type: {item_type}\n"
        f"Claim: {item_text}\n"
        f"Evidence:\n{wrap_untrusted_transcript(cited_span)}"
    )
    request = LLMCompletionRequest(
        messages=[
            LLMMessage(role="system", content=system_prompt),
            LLMMessage(role="user", content=user_content),
        ],
        agent_name="reviewer",
    )
    output, response = await complete_structured(provider, request, ReviewOutput)
    return output, prompt_version, response
