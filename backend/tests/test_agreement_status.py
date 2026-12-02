"""Agreement status transition rules."""

import pytest

from app.schemas.job import AgreementStatus as S
from app.services.agreement_status import InvalidTransition, validate_transition


@pytest.mark.parametrize(
    "current,target",
    [
        (S.draft, S.awaiting_confirmation),
        (S.awaiting_confirmation, S.confirmation_recorded),
        (S.awaiting_confirmation, S.revision_pending),
        (S.awaiting_confirmation, S.acknowledgement_submitted),
        (S.revision_pending, S.awaiting_confirmation),
        (S.revision_pending, S.confirmation_recorded),
        (S.confirmation_recorded, S.acknowledgement_submitted),
        (S.confirmation_recorded, S.revision_pending),
        (S.acknowledgement_submitted, S.revision_pending),
    ],
)
def test_allowed_transitions(current, target):
    validate_transition(current, target)  # no exception


@pytest.mark.parametrize("current", [s for s in S if s != S.cancelled])
def test_any_status_can_cancel(current):
    validate_transition(current, S.cancelled)


@pytest.mark.parametrize(
    "current,target",
    [
        # skipping steps
        (S.draft, S.confirmation_recorded),
        (S.draft, S.revision_pending),
        (S.draft, S.acknowledgement_submitted),
        (S.revision_pending, S.acknowledgement_submitted),
        (S.acknowledgement_submitted, S.confirmation_recorded),
        (S.acknowledgement_submitted, S.awaiting_confirmation),
        # cancelled is terminal
        (S.cancelled, S.draft),
        (S.cancelled, S.awaiting_confirmation),
        (S.cancelled, S.confirmation_recorded),
        # no-op transitions are rejected too
        (S.draft, S.draft),
        (S.awaiting_confirmation, S.awaiting_confirmation),
        (S.cancelled, S.cancelled),
    ],
)
def test_forbidden_transitions(current, target):
    with pytest.raises(InvalidTransition):
        validate_transition(current, target)


def test_invalid_transition_carries_statuses():
    with pytest.raises(InvalidTransition) as exc_info:
        validate_transition(S.draft, S.confirmation_recorded)
    assert exc_info.value.current is S.draft
    assert exc_info.value.target is S.confirmation_recorded
    assert "draft" in str(exc_info.value)
    assert "confirmation_recorded" in str(exc_info.value)
