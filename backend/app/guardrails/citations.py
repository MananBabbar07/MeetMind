from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class CitationBounds:
    start_ms: int
    end_ms: int


@dataclass(frozen=True, slots=True)
class CitationValidationResult:
    valid: bool
    reason: str | None = None


def validate_citation(
    *,
    segment_ids: list[str],
    timestamp_start_ms: int,
    timestamp_end_ms: int,
    valid_segments: dict[str, CitationBounds],
    meeting_duration_ms: int,
) -> CitationValidationResult:
    if not segment_ids:
        return CitationValidationResult(valid=False, reason="Missing cited segment_ids")
    missing = [seg_id for seg_id in segment_ids if seg_id not in valid_segments]
    if missing:
        return CitationValidationResult(
            valid=False,
            reason=f"Unknown cited segment_ids: {', '.join(missing)}",
        )
    if timestamp_start_ms < 0 or timestamp_end_ms < timestamp_start_ms:
        return CitationValidationResult(valid=False, reason="Invalid timestamp range")
    if meeting_duration_ms > 0 and timestamp_end_ms > meeting_duration_ms + 1000:
        return CitationValidationResult(
            valid=False,
            reason=f"Timestamp {timestamp_end_ms}ms exceeds meeting bounds {meeting_duration_ms}ms",
        )
    cited_start = min(valid_segments[seg_id].start_ms for seg_id in segment_ids)
    cited_end = max(valid_segments[seg_id].end_ms for seg_id in segment_ids)
    if timestamp_end_ms < cited_start or timestamp_start_ms > cited_end:
        return CitationValidationResult(
            valid=False,
            reason="Item timestamps do not overlap cited segments",
        )
    return CitationValidationResult(valid=True)
