"""Our own trained job-detail tagger (averaged perceptron)."""

from app.services import job_tagger
from app.services.own_extractor import read
from scripts.evaluate_job_tagger import (
    FRESH_MESSAGES,
    NEW_MESSAGES,
    compare,
    unseen_scores,
)
from scripts.evaluate_own_extractor import CASES


def test_recognises_names_it_never_saw():
    values = job_tagger.read("Perlukan segera juruteknik untuk Harmoni Events di Kuantan")
    assert values == {
        "job_title": "juruteknik",
        "hiring_party": "Harmoni Events",
        "work_location": "Kuantan",
    }


def test_stays_quiet_without_details():
    assert job_tagger.read("Ada kerja part time minggu depan, nanti saya bagitau detail") == {}


def test_precise_on_unseen_synthetic_messages():
    precision, _ = unseen_scores()
    assert precision >= 0.9


def test_adds_no_wrong_values_to_our_rules():
    for messages in (CASES, NEW_MESSAGES, FRESH_MESSAGES):
        scores = compare(messages)
        rules_right, rules_wrong = scores["rules"]
        model_right, model_wrong = scores["rules + model"]
        assert model_wrong == rules_wrong
        assert model_right >= rules_right


def test_fills_only_what_the_rules_missed():
    text = "Teguh Logistics perlukan 4 orang loader di gudang Shah Alam, RM90 sehari"
    assert "job_title" not in read(text, use_model=False)
    values = read(text)
    assert values["job_title"] == "Loader"
    assert values["work_location"] == "Shah Alam"  # from the rules
