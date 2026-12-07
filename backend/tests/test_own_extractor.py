"""Our own rule-based job-detail extractor."""

from datetime import date, time
from unittest.mock import patch

from app.services import ai_adapter
from app.services.own_extractor import is_complete, read
from scripts.evaluate_own_extractor import evaluate

TUESDAY = date(2026, 12, 8)


def test_reads_title_place_and_names():
    values = read("Hi Aina, Sabtu ni jaga booth kat Ipoh 10am-6pm, upah RM120. - Encik Faiz")
    assert values["job_title"] == "Jaga booth"
    assert values["work_location"] == "Ipoh"
    assert values["worker_name"] == "Aina"
    assert values["hiring_party"] == "Encik Faiz"


def test_nothing_is_guessed():
    values = read("Boleh tolong saya esok?")
    for name in ("job_title", "work_location", "hiring_party", "worker_name"):
        assert name not in values


def test_labelled_examples_have_no_wrong_values():
    scores, _, complete = evaluate()
    assert sum(scores["wrong"].values()) == 0
    assert complete >= 10


def test_reads_business_benefits_duties_and_duration():
    values = read(
        "Faiz Events perlukan setup crew di Seremban, 4 jam, RM100 plus minyak ditanggung,"
        " makan disediakan, pakai baju hitam, motor sendiri"
    )
    assert values["hiring_party"] == "Faiz Events"
    assert values["benefits"] == "minyak ditanggung, makan disediakan"
    assert values["responsibilities"] == "pakai baju hitam, motor sendiri"
    assert values["working_duration"] == "4 hours"


def test_signature_beats_business_name():
    values = read("Crew untuk Faiz Events di Ipoh, RM90 - Kak Mira")
    assert values["hiring_party"] == "Kak Mira"


def test_hourly_rate_is_not_a_duration():
    for text in ("Barista RM9 per hour", "Tuition RM45 sejam", "RM15/jam"):
        assert "working_duration" not in read(text)


def test_extras_fill_blanks_but_never_replace_the_ai(monkeypatch):
    text = "Jumaat ni jaga booth kat Ipoh, 4 jam, RM85, makan disediakan, pakai baju hitam"
    answer = {"benefits": "Makan tengah hari", "working_duration": None}
    result, _ = _extract(monkeypatch, False, answer, text)
    assert result.benefits == "Makan tengah hari"  # the AI's answer stays
    assert result.working_duration == "4 hours"  # blank, so filled
    assert result.responsibilities == "pakai baju hitam"


def _extract(monkeypatch, own_first: bool, ai_answer: dict, text: str = ""):
    calls = []

    class _Provider:
        def extract_job_information(self, text, today=None):
            calls.append(text)
            return ai_answer

    settings = ai_adapter.get_settings()
    monkeypatch.setattr(settings, "use_mock_ai", False)
    monkeypatch.setattr(settings, "own_extractor_first", own_first)
    with (
        patch.object(ai_adapter, "get_provider", return_value=_Provider()),
        patch.object(ai_adapter, "_call_ai_engine", side_effect=lambda fn: fn()),
    ):
        result = ai_adapter.extract(
            text or "Jumaat ni boleh jaga booth kat Ipoh? Upah RM85.", "2026-12-08"
        )
    return result, calls


def test_switch_on_skips_the_ai_when_complete(monkeypatch):
    result, calls = _extract(monkeypatch, True, {})
    assert calls == []
    assert (result.job_title, result.work_location) == ("Jaga booth", "Ipoh")
    assert result.work_date == date(2026, 12, 11)


def test_switch_off_by_default_still_asks_the_ai_and_fills_blanks(monkeypatch):
    result, calls = _extract(monkeypatch, False, {"job_title": None, "work_location": "Ipoh"})
    assert len(calls) == 1
    assert result.job_title == "Jaga booth"  # filled by our reader
    assert result.work_location == "Ipoh"


def test_incomplete_result_is_not_enough_to_skip():
    assert not is_complete(read("Upah RM85", TUESDAY))
    assert is_complete(read("Jaga booth kat Ipoh 10am-6pm, RM85", TUESDAY))
    assert read("Jaga booth kat Ipoh 10am-6pm, RM85")["start_time"] == time(10)


def test_clear_date_fills_a_blank_ai_date(monkeypatch):
    result, _ = _extract(monkeypatch, False, {"work_date": None})
    assert result.work_date == date(2026, 12, 11)
