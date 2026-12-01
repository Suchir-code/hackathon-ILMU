"""Legal routing rules: every combination of is_citizen_pr x worker_type.

Rules under test:
  part_time_employee            -> employment_act (any nationality)
  citizen/PR + per_job          -> gig_workers_act
  anything else (incl. unknown) -> general
"""
import pytest

from app.services.legal_routing import DISCLAIMER, legal_routing, route_law


@pytest.mark.parametrize(
    "is_citizen_pr,worker_type,expected",
    [
        # part_time_employee -> employment_act, regardless of nationality
        (True, "part_time_employee", "employment_act"),
        (False, "part_time_employee", "employment_act"),
        (None, "part_time_employee", "employment_act"),
        # citizen/PR + per_job -> gig_workers_act
        (True, "per_job", "gig_workers_act"),
        # non-citizen + per_job -> general
        (False, "per_job", "general"),
        (None, "per_job", "general"),
        # everything else -> general
        (True, None, "general"),
        (False, None, "general"),
        (None, None, "general"),
    ],
)
def test_route_law_all_combinations(is_citizen_pr, worker_type, expected):
    assert route_law(is_citizen_pr, worker_type) == expected


@pytest.mark.parametrize(
    "is_citizen_pr,worker_type,expected_routing",
    [
        (True, "per_job", "gig_workers_act"),
        (False, "part_time_employee", "employment_act"),
        (None, None, "general"),
    ],
)
def test_legal_routing_result_shape(is_citizen_pr, worker_type, expected_routing):
    result = legal_routing(is_citizen_pr, worker_type)
    assert result.routing == expected_routing
    assert result.disclaimer == DISCLAIMER
    assert result.rights.law
    assert isinstance(result.rights.title, str)
    assert isinstance(result.rights.summary, str)
    assert result.rights.source_name
    assert result.rights.source_url.startswith("http")


def test_disclaimer_text():
    assert DISCLAIMER == "General information, not legal advice."


def test_unverified_entries_still_returned_with_flag():
    # All entries are verified: false for now; they must still come back so
    # the endpoint contract is stable, with verified: false visible.
    for citizen, wtype in [(True, "per_job"), (False, "part_time_employee"), (None, None)]:
        result = legal_routing(citizen, wtype)
        assert result.rights.verified is False


def test_missing_yaml_entry_raises(monkeypatch):
    import importlib

    lr = importlib.import_module("app.services.legal_routing")

    monkeypatch.setattr(lr, "_load_rights_config", lambda: {})
    with pytest.raises(RuntimeError):
        lr._rights_for("gig_workers_act")
