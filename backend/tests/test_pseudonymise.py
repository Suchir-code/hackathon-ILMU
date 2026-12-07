"""Names and street addresses reach the AI only as stand-ins."""

from unittest.mock import patch

from app.schemas.job import JobFields
from app.services import ai_adapter
from app.services.pseudonymise import Pseudonymiser


def masked(text: str) -> str:
    return Pseudonymiser().mask_text(text)


def test_names_after_titles_greetings_and_signatures():
    assert masked("Encik Faiz nak crew Sabtu ni") == "Encik PERSON_A nak crew Sabtu ni"
    assert masked("Hi Aina, boleh kerja esok?") == "Hi PERSON_A, boleh kerja esok?"
    assert masked("Upah RM120. - Puan Siti Aminah") == "Upah RM120. - Puan PERSON_A"
    assert masked("Nama saya Ahmad bin Ali") == "Nama saya PERSON_A"


def test_street_addresses_but_not_towns():
    assert masked("Datang No 12, Jalan Mawar 3, Ipoh") == "Datang ADDRESS_A, Ipoh"
    assert masked("Booth di Mid Valley, Kuala Lumpur") == "Booth di Mid Valley, Kuala Lumpur"


def test_job_details_are_never_hidden():
    text = "Jumaat ni boleh jaga booth kat Ipoh, 10 pagi sampai 6 petang? Upah RM120."
    assert masked(text) == text
    assert masked("Encik Faiz Sabtu ni RM85") == "Encik PERSON_A Sabtu ni RM85"
    assert masked("Hi Semua, kerja jalan kaki je") == "Hi Semua, kerja jalan kaki je"
    assert masked("Hi Boss, esok boleh mula 9 pagi?") == "Hi Boss, esok boleh mula 9 pagi?"


def test_same_person_gets_the_same_stand_in():
    text = "Encik Faiz (Faiz Events) perlukan crew. Call Faiz."
    assert masked(text) == "Encik PERSON_A (PERSON_A Events) perlukan crew. Call PERSON_A."


def test_answer_is_restored_exactly():
    swap = Pseudonymiser()
    swap.mask_text("Encik Faiz, No 12 Jalan Mawar 3. Hi Aina")
    answer = JobFields(
        hiring_party="Encik PERSON_A",
        worker_name="PERSON_B",
        work_location="ADDRESS_A, Ipoh",
        source_quotes={"hiring_party": "Encik PERSON_A"},
    )
    restored = swap.restore_fields(answer)
    assert restored.hiring_party == "Encik Faiz"
    assert restored.worker_name == "Aina"
    assert restored.work_location == "No 12 Jalan Mawar 3, Ipoh"
    assert restored.source_quotes == {"hiring_party": "Encik Faiz"}


def test_confirmed_agreement_names_are_hidden_in_follow_ups():
    swap = Pseudonymiser()
    confirmed = swap.mask_fields(JobFields(hiring_party="Encik Faiz", worker_name="Aina"))
    assert (confirmed.hiring_party, confirmed.worker_name) == ("Encik PERSON_A", "PERSON_B")
    assert swap.mask_text("Aina, kerja sampai 8 malam") == "PERSON_B, kerja sampai 8 malam"


def _run_extract(monkeypatch, enabled: bool) -> tuple[str, JobFields]:
    seen = {}

    class _Provider:
        def extract_job_information(self, text, today=None):
            seen["text"] = text
            return {"hiring_party": "Encik PERSON_A"} if enabled else {"hiring_party": "Encik Faiz"}

    settings = ai_adapter.get_settings()
    monkeypatch.setattr(settings, "use_mock_ai", False)
    monkeypatch.setattr(settings, "mask_names_for_ai", enabled)
    with (
        patch.object(ai_adapter, "get_provider", return_value=_Provider()),
        patch.object(ai_adapter, "_call_ai_engine", side_effect=lambda fn: fn()),
    ):
        result = ai_adapter.extract("Encik Faiz perlukan crew, upah RM120")
    return seen["text"], result


def test_extraction_uses_stand_ins_and_restores(monkeypatch):
    sent, result = _run_extract(monkeypatch, enabled=True)
    assert sent == "Encik PERSON_A perlukan crew, upah RM120"
    assert result.hiring_party == "Encik Faiz"


def test_switch_turns_it_off(monkeypatch):
    sent, result = _run_extract(monkeypatch, enabled=False)
    assert sent == "Encik Faiz perlukan crew, upah RM120"
    assert result.hiring_party == "Encik Faiz"
