import struct
import uuid
from dataclasses import dataclass
from typing import Any, Literal

from pydantic import BaseModel, Field

PROTOCOL_VERSION = "1"
CHANNEL_MIC = 0
CHANNEL_TAB = 1
BINARY_HEADER_SIZE = 5


def speaker_for_channel(channel: int) -> str:
    return "You" if channel == CHANNEL_MIC else "Others"


def channel_name(channel: int) -> Literal["mic", "tab"]:
    return "mic" if channel == CHANNEL_MIC else "tab"


@dataclass(frozen=True)
class AudioFrame:
    seq: int
    channel: int
    pcm16: bytes


def encode_audio_frame(seq: int, channel: int, pcm16: bytes) -> bytes:
    if channel not in (CHANNEL_MIC, CHANNEL_TAB):
        raise ValueError(f"Unsupported channel tag: {channel}")
    return struct.pack(">IB", seq, channel) + pcm16


def decode_audio_frame(data: bytes) -> AudioFrame:
    if len(data) < BINARY_HEADER_SIZE:
        raise ValueError("Audio frame shorter than 5-byte header")
    seq, channel = struct.unpack(">IB", data[:BINARY_HEADER_SIZE])
    if channel not in (CHANNEL_MIC, CHANNEL_TAB):
        raise ValueError(f"Unsupported channel tag: {channel}")
    pcm16 = data[BINARY_HEADER_SIZE:]
    if len(pcm16) % 2 != 0:
        raise ValueError("PCM16 payload must have an even byte count")
    return AudioFrame(seq=int(seq), channel=int(channel), pcm16=pcm16)


class AuthMessage(BaseModel):
    type: Literal["auth"]
    protocol_version: str = PROTOCOL_VERSION
    token: str = Field(min_length=1)


class StartMessage(BaseModel):
    type: Literal["start"]
    protocol_version: str = PROTOCOL_VERSION
    meeting_id: uuid.UUID
    consent_notice_version: str = ""
    last_seq: int = Field(default=0, ge=0)


class RefreshMessage(BaseModel):
    type: Literal["refresh"]
    protocol_version: str = PROTOCOL_VERSION
    token: str = Field(min_length=1)


class AckMessage(BaseModel):
    type: Literal["ack"]
    protocol_version: str = PROTOCOL_VERSION
    last_seq: int = Field(ge=0)


class QuestionMessage(BaseModel):
    type: Literal["question"]
    protocol_version: str = PROTOCOL_VERSION
    text: str = Field(min_length=1, max_length=2000)


class StopMessage(BaseModel):
    type: Literal["stop"]
    protocol_version: str = PROTOCOL_VERSION


ClientMessage = (
    AuthMessage | StartMessage | RefreshMessage | AckMessage | QuestionMessage | StopMessage
)


def parse_client_message(payload: dict[str, Any]) -> ClientMessage:
    msg_type = payload.get("type")
    if msg_type == "auth":
        return AuthMessage.model_validate(payload)
    if msg_type == "start":
        return StartMessage.model_validate(payload)
    if msg_type == "refresh":
        return RefreshMessage.model_validate(payload)
    if msg_type == "ack":
        return AckMessage.model_validate(payload)
    if msg_type == "question":
        return QuestionMessage.model_validate(payload)
    if msg_type == "stop":
        return StopMessage.model_validate(payload)
    raise ValueError(f"Unsupported message type: {msg_type}")


class StatusMessage(BaseModel):
    type: Literal["status"] = "status"
    protocol_version: str = PROTOCOL_VERSION
    state: str
    meeting_id: str | None = None
    message: str | None = None


class SessionResumedMessage(BaseModel):
    type: Literal["session_resumed"] = "session_resumed"
    protocol_version: str = PROTOCOL_VERSION
    meeting_id: str
    last_seq: int
    cursor_ms: int


class CaptionPartialMessage(BaseModel):
    type: Literal["caption_partial"] = "caption_partial"
    protocol_version: str = PROTOCOL_VERSION
    speaker: str
    channel: Literal["mic", "tab"]
    start_ms: int
    end_ms: int
    text: str


class CaptionFinalMessage(BaseModel):
    type: Literal["caption_final"] = "caption_final"
    protocol_version: str = PROTOCOL_VERSION
    speaker: str
    channel: Literal["mic", "tab"]
    start_ms: int
    end_ms: int
    text: str
    sequence_num: int


class ItemCandidateMessage(BaseModel):
    type: Literal["item_candidate"] = "item_candidate"
    protocol_version: str = PROTOCOL_VERSION
    candidate_id: str
    item_type: Literal["action_item", "decision", "open_question"]
    text: str
    judge_score: float
    timestamp_start_ms: int
    timestamp_end_ms: int
    decision_detected: bool = False
    advisory_only: bool = True


class QAAnswerMessage(BaseModel):
    type: Literal["qa_answer"] = "qa_answer"
    protocol_version: str = PROTOCOL_VERSION
    question: str
    answer: str
    citations: list[dict[str, Any]]
    delivery: Literal["text"] = "text"


class DegradedMessage(BaseModel):
    type: Literal["degraded"] = "degraded"
    protocol_version: str = PROTOCOL_VERSION
    reason: str
    window_seconds: int
    queue_depth: int


class ErrorMessage(BaseModel):
    type: Literal["error"] = "error"
    protocol_version: str = PROTOCOL_VERSION
    code: str
    message: str
