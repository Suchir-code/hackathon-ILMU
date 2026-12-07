"""ILMU is not called when the answer is already known or cannot change."""

from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock, patch
from uuid import uuid4

import pytest

from app.schemas.job import JobFields
from app.services import clarification, job_pipeline
from app.services.simple_fields import may_change_terms

USER = uuid4()


def _run_pipeline(previous_row):
    extractor = MagicMock(return_value=JobFields(job_title="AI answer"))
    with (
        patch.object(job_pipeline, "jobs_repo") as jobs,
        patch.object(job_pipeline, "risk_repo"),
        patch.object(job_pipeline, "_extract_with_today", extractor),
    ):
        jobs.find_same_text_extraction.return_value = previous_row
        jobs.create_submission.return_value = {"id": str(uuid4())}
        payload = job_pipeline.analyse_and_store(USER, "Jaga booth RM85", "text")
    return payload, extractor


def test_same_text_today_reuses_the_earlier_answer():
    now = datetime.now(timezone.utc).isoformat()
    row = {"extracted_fields": {"job_title": "Saved"}, "created_at": now}
    payload, extractor = _run_pipeline(row)
    extractor.assert_not_called()
    assert payload["fields"].job_title == "Saved"


def test_same_text_from_another_day_asks_the_ai_again():
    old = (datetime.now(timezone.utc) - timedelta(days=2)).isoformat()
    row = {"extracted_fields": {"job_title": "Saved"}, "created_at": old}
    payload, extractor = _run_pipeline(row)
    extractor.assert_called_once()
    assert payload["fields"].job_title == "AI answer"


def test_new_text_asks_the_ai():
    payload, extractor = _run_pipeline(None)
    extractor.assert_called_once()


def test_same_clarification_is_drafted_once():
    clarification._DRAFTS.clear()
    fields = JobFields(job_title="Jaga booth")
    with patch("app.services.ai_adapter.generate_message", return_value="Draft") as ai:
        first = clarification.build_message(fields, "ms")
        second = clarification.build_message(fields, "ms")
    assert first == second == "Draft"
    ai.assert_called_once()


@pytest.mark.parametrize("text", ["ok see you", "Terima kasih!", "noted bos", "on the way"])
def test_replies_that_cannot_change_terms(text):
    assert not may_change_terms(text)


@pytest.mark.parametrize(
    "text",
    [
        "Kerja sampai 8 malam ya",
        "Upah jadi RM70 je",
        "Lokasi tukar ke Shah Alam",
        "Sabtu cancel",
        "Bawa baju hitam",
        "start earlier tomorrow",
    ],
)
def test_possible_changes_still_go_to_the_ai(text):
    assert may_change_terms(text)
