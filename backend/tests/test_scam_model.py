"""Our own scam classifier, a second opinion beside the rules."""

from app.services.risk import assess_risk
from app.services.scam_model import THRESHOLD, scam_probability


def test_flags_a_scam_the_rules_miss():
    result = assess_risk("Like youtube videos and earn instantly, withdraw anytime")
    assert [i.type for i in result.indicators] == ["possible_scam_pattern"]


def test_leaves_ordinary_jobs_alone():
    for text in (
        "Jumaat ni boleh jaga booth kat Ipoh? Upah RM85.",
        "Kerja sampai 8 malam ya, bayaran sama RM120.",
        "We need an event crew this Saturday, 8am to 6pm, RM120.",
    ):
        assert assess_risk(text).indicators == [], text


def test_rule_hits_are_not_duplicated_by_the_model():
    result = assess_risk("Bayar deposit RM50 dulu, kerja online mudah RM300 sehari")
    assert "possible_scam_pattern" not in [i.type for i in result.indicators]


def test_chat_shorthand_reads_like_full_words():
    short = scam_probability("sy cari org nk kerja online, x perlu pengalaman, dpt rm300 sehari")
    full = scam_probability(
        "saya cari orang nak kerja online, tak perlu pengalaman, dapat rm300 sehari"
    )
    assert short == full
    assert short >= THRESHOLD


def test_too_little_text_is_not_judged():
    assert scam_probability("join now") < THRESHOLD
    assert scam_probability("") == 0.0
