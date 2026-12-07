"""Regressions found by testing the live app."""

from app.api.confirmations import PUBLIC_VIEW_FIELDS
from app.schemas.confirmations import ConfirmView
from app.services.change_detection import _explain


def test_change_from_an_unstated_value_never_says_none():
    bm, en = _explain("working_duration", "other_change", None, "10 hours", None)
    assert "None" not in bm + en
    assert "not stated before" in en


def test_shared_agreement_includes_currency():
    assert "currency" in PUBLIC_VIEW_FIELDS
    assert "currency" in ConfirmView.model_fields
