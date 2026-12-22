from app.db.models.pipeline import DiarizationStatus
from app.pipeline.diarize import (
    PyannoteDiarizer,
    SpeakerTurn,
    align_words_to_turns,
    group_words_into_segments,
)
from app.pipeline.transcribe import WordTimestamp


def test_align_words_by_max_overlap_and_group_segments() -> None:
    words = [
        WordTimestamp(word="Hello", start_ms=0, end_ms=500, probability=0.9),
        WordTimestamp(word="team", start_ms=500, end_ms=1000, probability=0.95),
        WordTimestamp(word="Ship", start_ms=1100, end_ms=1600, probability=0.88),
        WordTimestamp(word="Friday", start_ms=1600, end_ms=2200, probability=0.92),
    ]
    turns = [
        SpeakerTurn(speaker_label="SPEAKER_00", start_ms=0, end_ms=1050),
        SpeakerTurn(speaker_label="SPEAKER_01", start_ms=1050, end_ms=2500),
    ]
    aligned = align_words_to_turns(words, turns)
    assert [w.speaker_label for w in aligned] == [
        "SPEAKER_00",
        "SPEAKER_00",
        "SPEAKER_01",
        "SPEAKER_01",
    ]
    grouped = group_words_into_segments(aligned)
    assert len(grouped) == 2
    assert grouped[0].text == "Hello team"
    assert grouped[0].speaker_label == "SPEAKER_00"
    assert grouped[1].text == "Ship Friday"
    assert grouped[1].speaker_label == "SPEAKER_01"


def test_align_words_falls_back_to_speaker_without_turns() -> None:
    words = [WordTimestamp(word="Testing", start_ms=0, end_ms=400)]
    aligned = align_words_to_turns(words, [])
    assert aligned[0].speaker_label == "Speaker"


async def test_pyannote_skips_gracefully_without_hf_token() -> None:
    diarizer = PyannoteDiarizer(hf_token="")
    result = await diarizer.diarize(b"wav")
    assert result.status == DiarizationStatus.SKIPPED_NO_TOKEN
    assert result.turns == []
