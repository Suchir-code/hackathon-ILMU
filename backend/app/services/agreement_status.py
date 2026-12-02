"""Agreement status transition rules (SRS 9.2).

One source of truth for what moves an agreement is allowed to make:

    draft ─────────────► awaiting_confirmation ─────────────► confirmation_recorded
                              ▲        │        │                   │
                              │        │        └──► acknowledgement_submitted
                              │        └──────────────────► revision_pending
                              │                                   │
                              └───────────────────────────────────┘
                                  (back after rework)

    any non-cancelled ─────────────────────────────────────► cancelled

Terminal: cancelled. Everything else that isn't drawn above is rejected.
"""

from app.schemas.job import AgreementStatus

# Allowed transitions: current status -> set of reachable statuses.
TRANSITIONS: dict[AgreementStatus, set[AgreementStatus]] = {
    AgreementStatus.draft: {
        AgreementStatus.awaiting_confirmation,
        AgreementStatus.cancelled,
    },
    AgreementStatus.awaiting_confirmation: {
        AgreementStatus.confirmation_recorded,
        AgreementStatus.revision_pending,
        AgreementStatus.acknowledgement_submitted,  # worker records their own acknowledgement
        AgreementStatus.cancelled,
    },
    AgreementStatus.revision_pending: {
        AgreementStatus.awaiting_confirmation,
        AgreementStatus.confirmation_recorded,  # reject flow: back to confirmed state
        AgreementStatus.cancelled,
    },
    AgreementStatus.confirmation_recorded: {
        AgreementStatus.acknowledgement_submitted,
        AgreementStatus.revision_pending,
        AgreementStatus.cancelled,
    },
    AgreementStatus.acknowledgement_submitted: {
        AgreementStatus.revision_pending,
        AgreementStatus.cancelled,
    },
    AgreementStatus.cancelled: set(),
}


class InvalidTransition(Exception):
    """Raised when a status change is not allowed."""

    def __init__(self, current: AgreementStatus, target: AgreementStatus):
        self.current = current
        self.target = target
        super().__init__(f"Cannot move agreement from '{current.value}' to '{target.value}'.")


def validate_transition(current: AgreementStatus, target: AgreementStatus) -> None:
    """Raise InvalidTransition if moving current -> target is not allowed.

    Same-status transitions are rejected too: a status change should mean
    something, and a no-op update can hide bugs.
    """
    if target not in TRANSITIONS.get(current, set()):
        raise InvalidTransition(current, target)
