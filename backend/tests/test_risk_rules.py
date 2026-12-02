"""Risk rule engine: each rule fires on a scam example, normal jobs stay clean."""

from app.schemas.job import AssessmentStatus
from app.services.risk import assess_risk


def _types(text):
    return [i.type for i in assess_risk(text).indicators]


def test_upfront_payment_deposit():
    result = assess_risk("Kerja part time, hantar deposit RM50 dulu sebelum mula")
    assert _types("Kerja part time, hantar deposit RM50 dulu sebelum mula") == [
        "upfront_payment_request"
    ]
    assert result.assessment_status is AssessmentStatus.warning_signs_detected


def test_upfront_payment_yuran_pendaftaran():
    assert "upfront_payment_request" in _types("Sila hantar yuran pendaftaran RM100 untuk join")


def test_upfront_payment_english_fee():
    assert "upfront_payment_request" in _types("Pay a RM30 fee to register for this job")


def test_otp_request():
    assert _types("Berikan OTP anda untuk pengesahan pembayaran") == ["otp_or_bank_login_request"]


def test_tac_code_request():
    assert "otp_or_bank_login_request" in _types("hantar TAC code yang bank hantar tu")


def test_bank_login_request():
    assert "otp_or_bank_login_request" in _types("bagi username dan password bank you")


def test_suspicious_shortened_link():
    assert "suspicious_link" in _types("click bit.ly/abc123 untuk detail kerja")


def test_suspicious_wame_link():
    assert "suspicious_link" in _types("join kat wa.me/60123456789 ya")


def test_unrealistic_pay():
    assert "unrealistic_pay" in _types("Gaji RM8000 sehari kerja sangat mudah dari rumah")


def test_ic_photo_request():
    assert "ic_photo_request" in _types("Hantar gambar IC depan dan belakang untuk rekod")


def test_ic_photo_request_kad_pengenalan():
    assert "ic_photo_request" in _types("sila hantar salinan kad pengenalan anda")


def test_multiple_rules_fire_together():
    text = "hantar deposit RM50, OTP anda, dan gambar IC. detail: bit.ly/xyz9"
    types = _types(text)
    for expected in (
        "upfront_payment_request",
        "otp_or_bank_login_request",
        "ic_photo_request",
        "suspicious_link",
    ):
        assert expected in types


def test_indicators_have_explanation_and_masked_evidence():
    result = assess_risk("hantar deposit RM50 dulu")
    indicator = result.indicators[0]
    assert indicator.type == "upfront_payment_request"
    assert indicator.explanation
    assert "deposit RM50" in indicator.evidence


def test_normal_job_no_warning_signs():
    text = (
        "Hi, Sabtu 13 Dis ada wedding kat Dewan Seri Kembangan. Crew 8am-6pm, "
        "RM120 sehari, bayar lepas event via bank transfer. Pakai baju hitam."
    )
    result = assess_risk(text)
    assert result.assessment_status is AssessmentStatus.no_warning_signs_identified
    assert result.indicators == []


def test_normal_freelance_job_english():
    text = (
        "Need a photographer for event on 2026-12-13, RM150/day, lunch provided, pay after event."
    )
    result = assess_risk(text)
    assert result.assessment_status is AssessmentStatus.no_warning_signs_identified


def test_normal_pay_not_flagged():
    # RM120/day is realistic; the unrealistic rule starts at RM5000+.
    assert "unrealistic_pay" not in _types("Crew kerja RM120 sehari okay?")


def test_one_indicator_per_rule_not_per_match():
    text = "deposit RM50 dulu, dan bayar fee lagi sekali"
    # Both 'deposit' and 'pay fee' match the upfront rule, but one indicator.
    assert _types(text).count("upfront_payment_request") == 1
