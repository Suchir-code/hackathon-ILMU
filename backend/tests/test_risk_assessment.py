"""Pydantic validation for the RiskAssessment / RiskIndicator models."""
import pytest
from pydantic import ValidationError

from app.schemas.models import (
    AssessmentStatus,
    RiskAssessment,
    RiskIndicator,
)


def test_default_assessment_status():
    risk = RiskAssessment()
    assert risk.assessment_status is AssessmentStatus.no_warning_signs_identified
    assert risk.assessment_status == "no_warning_signs_identified"
    assert risk.indicators == []


def test_all_assessment_statuses_accepted():
    for status in AssessmentStatus:
        risk = RiskAssessment(assessment_status=status)
        assert risk.assessment_status is status


def test_invalid_assessment_status_rejected():
    with pytest.raises(ValidationError):
        RiskAssessment(assessment_status="definitely_a_scam")


def test_indicator_missing_explanation_rejected():
    with pytest.raises(ValidationError):
        RiskIndicator(type="upfront_payment_request")


def test_indicator_with_evidence_optional():
    indicator = RiskIndicator(
        type="upfront_payment_request",
        explanation="The hiring party asks the worker to pay before starting.",
    )
    assert indicator.evidence is None

    with_evidence = RiskIndicator(
        type="upfront_payment_request",
        explanation="The hiring party asks the worker to pay before starting.",
        evidence="\"Deposit RM50 dulu\"",
    )
    assert with_evidence.evidence == "\"Deposit RM50 dulu\""


def test_risk_assessment_with_indicators():
    risk = RiskAssessment(
        assessment_status=AssessmentStatus.warning_signs_detected,
        indicators=[
            RiskIndicator(
                type="upfront_payment_request",
                explanation="Worker asked to pay a deposit before starting.",
                evidence="\"Deposit RM50 dulu sebelum confirm\"",
            )
        ],
    )
    assert risk.assessment_status is AssessmentStatus.warning_signs_detected
    assert risk.indicators[0].type == "upfront_payment_request"


def test_indicator_dict_missing_explanation_rejected():
    # Indicators built from dicts (e.g. from the DB) must also validate.
    with pytest.raises(ValidationError):
        RiskAssessment(indicators=[{"type": "upfront_payment_request"}])
