from pydantic import BaseModel, Field

from app.agents.prompt_loader import load_prompt
from app.guardrails.injection import wrap_untrusted_transcript
from app.llm.interface import (
    LLMCompletionRequest,
    LLMCompletionResponse,
    LLMMessage,
    LLMProvider,
    complete_structured,
)


class JudgeOutput(BaseModel):
    faithfulness: float = Field(ge=0.0, le=1.0)
    specificity: float = Field(ge=0.0, le=1.0)
    completeness: float = Field(ge=0.0, le=1.0)
    rationale: str

    @property
    def composite_score(self) -> float:
        return round(
            (self.faithfulness * 0.5) + (self.specificity * 0.25) + (self.completeness * 0.25), 4
        )


async def run_judge(
    provider: LLMProvider,
    *,
    item_type: str,
    item_text: str,
    cited_span: str,
) -> tuple[JudgeOutput, str, LLMCompletionResponse]:
    system_prompt, prompt_version = load_prompt("judge", "v1")
    user_content = (
        f"Item type: {item_type}\n"
        f"Extracted item: {item_text}\n"
        f"Evidence:\n{wrap_untrusted_transcript(cited_span)}"
    )
    request = LLMCompletionRequest(
        messages=[
            LLMMessage(role="system", content=system_prompt),
            LLMMessage(role="user", content=user_content),
        ],
        agent_name="judge",
    )
    output, response = await complete_structured(provider, request, JudgeOutput)
    return output, prompt_version, response
