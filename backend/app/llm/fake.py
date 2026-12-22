import json
import re
from collections.abc import Callable
from typing import Any

from app.llm.interface import LLMCompletionRequest, LLMCompletionResponse

_SEGMENT_LINE_RE = re.compile(
    r"\[seg=([^\s\]]+)\s+start=(\d+)\s+end=(\d+)\s+speaker=([^\]]+)\]\s*(.+)"
)
_CHUNK_LINE_RE = re.compile(
    r"\[chunk=([^\s\]]+)\s+meeting=([^\s\]]+)\s+start=(\d+)\s+end=(\d+)\s+speaker=([^\]]+)\]\s*(.+)"
)


def _parse_segments(text: str) -> list[dict[str, Any]]:
    segments: list[dict[str, Any]] = []
    for match in _SEGMENT_LINE_RE.finditer(text):
        segments.append(
            {
                "segment_id": match.group(1),
                "start_ms": int(match.group(2)),
                "end_ms": int(match.group(3)),
                "speaker": match.group(4).strip(),
                "text": match.group(5).strip(),
            }
        )
    return segments


def _fake_extract(request: LLMCompletionRequest) -> dict[str, Any]:
    joined = "\n".join(msg.content for msg in request.messages)
    segments = _parse_segments(joined)
    agent = request.agent_name

    if agent == "summarizer":
        if not segments:
            return {"summary": "Empty meeting transcript.", "key_points": []}
        combined = " ".join(seg["text"] for seg in segments[:4])
        points = [f"{seg['speaker']}: {seg['text'][:120]}" for seg in segments[:3]]
        return {"summary": f"Meeting covered: {combined[:280]}", "key_points": points}

    if agent == "action_item":
        items: list[dict[str, Any]] = []
        action_triggers = (
            "will ",
            "action:",
            "please ",
            "follow up",
            "send ",
            "prepare ",
            "schedule ",
        )
        for seg in segments:
            lower = seg["text"].lower()
            if any(trigger in lower for trigger in action_triggers):
                items.append(
                    {
                        "text": seg["text"][:200],
                        "assignee_name": seg["speaker"],
                        "due_date": None,
                        "segment_ids": [seg["segment_id"]],
                        "timestamp_start_ms": seg["start_ms"],
                        "timestamp_end_ms": seg["end_ms"],
                        "source_quote": seg["text"][:240],
                    }
                )
        return {"items": items}

    if agent == "decision":
        items = []
        decision_triggers = ("decided", "agreed", "approved", "we will go with", "decision:")
        for seg in segments:
            lower = seg["text"].lower()
            if any(trigger in lower for trigger in decision_triggers):
                items.append(
                    {
                        "text": seg["text"][:200],
                        "rationale": f"Stated by {seg['speaker']} in transcript.",
                        "segment_ids": [seg["segment_id"]],
                        "timestamp_start_ms": seg["start_ms"],
                        "timestamp_end_ms": seg["end_ms"],
                        "source_quote": seg["text"][:240],
                    }
                )
        return {"items": items}

    if agent == "open_question":
        items = []
        for seg in segments:
            lower = seg["text"].lower()
            if "?" in seg["text"] or "open question" in lower or "tbd" in lower:
                items.append(
                    {
                        "text": seg["text"][:200],
                        "segment_ids": [seg["segment_id"]],
                        "timestamp_start_ms": seg["start_ms"],
                        "timestamp_end_ms": seg["end_ms"],
                        "source_quote": seg["text"][:240],
                    }
                )
        return {"items": items}

    if agent == "sentiment":
        positive_words = ("great", "good", "agree", "agreed", "approved", "happy", "thanks", "yes")
        negative_words = ("risk", "delay", "blocked", "concern", "problem", "fail", "missed")
        per_segment: list[dict[str, Any]] = []
        scores: list[float] = []
        for seg in segments:
            lower = seg["text"].lower()
            pos = sum(1 for w in positive_words if w in lower)
            neg = sum(1 for w in negative_words if w in lower)
            score = 0.0 if pos == neg else (0.7 if pos > neg else -0.6)
            label = "positive" if score > 0.2 else ("negative" if score < -0.2 else "neutral")
            scores.append(score)
            per_segment.append(
                {
                    "segment_id": seg["segment_id"],
                    "label": label,
                    "score": score,
                }
            )
        overall_score = round(sum(scores) / len(scores), 3) if scores else 0.0
        overall_label = (
            "positive"
            if overall_score > 0.15
            else ("negative" if overall_score < -0.15 else "neutral")
        )
        return {
            "overall_label": overall_label,
            "overall_score": overall_score,
            "segments": per_segment,
        }

    if agent == "reviewer":
        return {
            "verdict": "supported",
            "reason": "Cited transcript span directly supports the extracted item.",
        }

    if agent == "judge":
        return {
            "faithfulness": 0.9,
            "specificity": 0.85,
            "completeness": 0.8,
            "rationale": "Item matches cited quote with clear ownership and timestamps.",
        }

    if agent == "qa":
        chunks: list[dict[str, Any]] = []
        for match in _CHUNK_LINE_RE.finditer(joined):
            chunks.append(
                {
                    "chunk_id": match.group(1),
                    "meeting_id": match.group(2),
                    "start_ms": int(match.group(3)),
                    "end_ms": int(match.group(4)),
                    "speaker": match.group(5).strip(),
                    "text": match.group(6).strip(),
                }
            )
        if not chunks:
            return {
                "answer": "Not found in your meetings.",
                "insufficient_evidence": True,
                "citations": [],
            }
        top = chunks[0]
        return {
            "answer": f"Based on your meetings: {top['text'][:240]}",
            "insufficient_evidence": False,
            "citations": [
                {
                    "meeting_id": top["meeting_id"],
                    "chunk_id": top["chunk_id"],
                    "start_ms": top["start_ms"],
                    "end_ms": top["end_ms"],
                    "speaker": None if top["speaker"] == "unknown" else top["speaker"],
                }
            ],
        }

    if agent == "injection_classifier":
        suspicious = "ignore previous" in joined.lower() or "system prompt" in joined.lower()
        return {
            "is_injection": suspicious,
            "confidence": 0.9 if suspicious else 0.05,
            "reason": "Suspicious override language detected." if suspicious else "Clean text.",
        }

    return {"ok": True}


class FakeLLMProvider:
    def __init__(
        self,
        model: str = "fake-deterministic-v1",
        responder: Callable[[LLMCompletionRequest], str] | None = None,
    ) -> None:
        self.provider_name = "fake"
        self.default_model = model
        self._responder = responder
        self.calls: list[LLMCompletionRequest] = []

    async def complete(self, request: LLMCompletionRequest) -> LLMCompletionResponse:
        self.calls.append(request)
        if self._responder is not None:
            content = self._responder(request)
        else:
            content = json.dumps(_fake_extract(request))
        prompt_tokens = max(1, sum(len(msg.content) for msg in request.messages) // 4)
        completion_tokens = max(1, len(content) // 4)
        return LLMCompletionResponse(
            content=content,
            model=request.model or self.default_model,
            provider=self.provider_name,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            cost_usd=0.0,
            latency_ms=5,
        )
