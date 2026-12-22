import pytest

from app.db.models.meeting import MeetingStatus
from app.errors import AppError
from app.metrics.kappa import cohens_kappa
from app.pipeline.state_machine import assert_valid_transition, can_transition


def test_meeting_state_machine_transitions() -> None:
    assert can_transition(MeetingStatus.CREATED, MeetingStatus.UPLOADED) is True
    assert can_transition(MeetingStatus.UPLOADED, MeetingStatus.TRANSCRIBING) is True
    assert can_transition(MeetingStatus.TRANSCRIBING, MeetingStatus.DIARIZING) is True
    assert can_transition(MeetingStatus.DIARIZING, MeetingStatus.ANALYZING) is True
    assert can_transition(MeetingStatus.ANALYZING, MeetingStatus.REVIEWING) is True
    assert can_transition(MeetingStatus.REVIEWING, MeetingStatus.AWAITING_APPROVAL) is True
    assert can_transition(MeetingStatus.AWAITING_APPROVAL, MeetingStatus.FINALIZED) is True
    assert can_transition(MeetingStatus.FAILED, MeetingStatus.UPLOADED) is True
    assert can_transition(MeetingStatus.FINALIZED, MeetingStatus.UPLOADED) is False
    assert can_transition(MeetingStatus.CREATED, MeetingStatus.FINALIZED) is False

    with pytest.raises(AppError) as exc_info:
        assert_valid_transition(MeetingStatus.CREATED, MeetingStatus.FINALIZED)
    assert exc_info.value.status_code == 409


def test_cohens_kappa_cases() -> None:
    empty = cohens_kappa([])
    assert empty.kappa is None
    assert empty.sample_size == 0

    zero_var = cohens_kappa([("positive", "positive"), ("positive", "positive")])
    assert zero_var.kappa is None
    assert zero_var.observed_agreement == 1.0

    perfect = cohens_kappa(
        [
            ("positive", "positive"),
            ("positive", "positive"),
            ("negative", "negative"),
            ("negative", "negative"),
        ]
    )
    assert perfect.kappa == 1.0

    partial = cohens_kappa(
        [
            ("positive", "positive"),
            ("positive", "negative"),
            ("negative", "negative"),
            ("negative", "negative"),
        ]
    )
    assert partial.kappa is not None
    assert 0.0 < partial.kappa < 1.0
