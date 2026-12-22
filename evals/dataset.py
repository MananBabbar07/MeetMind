import json
from pathlib import Path

from pydantic import BaseModel, Field


class EvalSegment(BaseModel):
    segment_id: str
    speaker_label: str
    start_ms: int
    end_ms: int
    text: str


class EvalExpectedItem(BaseModel):
    text: str
    timestamp_start_ms: int
    timestamp_end_ms: int


class EvalJudgeCase(BaseModel):
    item_type: str
    item_text: str
    cited_span: str
    human_label: str


class EvalMeeting(BaseModel):
    id: str
    title: str
    duration_ms: int
    reference_transcript: str
    hypothesis_transcript: str
    segments: list[EvalSegment]
    expected_action_items: list[EvalExpectedItem] = Field(default_factory=list)
    expected_decisions: list[EvalExpectedItem] = Field(default_factory=list)
    expected_open_questions: list[EvalExpectedItem] = Field(default_factory=list)
    judge_cases: list[EvalJudgeCase] = Field(default_factory=list)


class EvalDataset(BaseModel):
    version: str
    meetings: list[EvalMeeting]


def load_dataset(path: Path) -> EvalDataset:
    raw = json.loads(path.read_text(encoding="utf-8"))
    return EvalDataset.model_validate(raw)
