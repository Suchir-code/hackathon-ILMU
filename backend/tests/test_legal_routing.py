"""Legal routing rules: every combination of is_citizen_pr x worker_type.

Rules under test:
  part_time_employee            -> employment_act (any nationality)
  citizen/PR + per_job          -> gig_workers_act
  anything else (incl. unknown) -> general
"""
import importlib
from pathlib import Path

import pytest

from app.services.legal_routing import DISCLAIMER, legal_routing, route_law

legal_routing_module = importlib.import_module("app.services.legal_routing")

FIXTURE_PATH = Path(__file__).parent / "fixtures" / "legal_rights.yaml"
PRODUCTION_PATH = Path(legal_routing_module.__file__).parent.parent / "core" / "legal_rights.yaml"


def _use_rights_file(monkeypatch, path):
    monkeypatch.setattr(legal_routing_module, "LEGAL_RIGHTS_PATH", path)
    legal_routing_module._load_rights_config.cache_clear()


@pytest.fixture
def fixture_rights(monkeypatch):
    """Load the test YAML (with verified items) instead of the production one."""
    _use_rights_file(monkeypatch, FIXTURE_PATH)
    yield
    legal_routing_module._load_rights_config.cache_clear()


@pytest.fixture
def production_rights(monkeypatch):
    """Load the real production YAML (all items verified: false)."""
    _use_rights_file(monkeypatch, PRODUCTION_PATH)
    yield
    legal_routing_module._load_rights_config.cache_clear()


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
def test_legal_routing_result_shape(fixture_rights, is_citizen_pr, worker_type, expected_routing):
    result = legal_routing(is_citizen_pr, worker_type)
    assert result.routing == expected_routing
    assert result.disclaimer == DISCLAIMER
    for item in result.rights:
        assert item.law
        assert isinstance(item.title, str)
        assert isinstance(item.summary, str)
        assert item.source_name
        assert item.source_url.startswith("http")


def test_disclaimer_text():
    assert DISCLAIMER == "General information, not legal advice."


def test_only_verified_items_returned(fixture_rights):
    result = legal_routing(True, "per_job")  # gig_workers_act
    assert len(result.rights) == 1  # the unverified gig item is filtered out
    assert result.rights[0].verified is True
    assert result.rights[0].law == "Gig Workers Act (test)"


def test_production_yaml_yields_no_rights_but_keeps_routing(production_rights):
    # The real config has all items verified: false, so rights must be empty
    # while routing and disclaimer are still returned.
    for citizen, wtype in [(True, "per_job"), (False, "part_time_employee"), (None, None)]:
        result = legal_routing(citizen, wtype)
        assert result.routing in ("gig_workers_act", "employment_act", "general")
        assert result.rights == []
        assert result.disclaimer == DISCLAIMER


def test_missing_yaml_key_yields_empty_rights(monkeypatch):
    monkeypatch.setattr(legal_routing_module, "_load_rights_config", lambda: {})
    result = legal_routing(True, "per_job")
    assert result.routing == "gig_workers_act"
    assert result.rights == []
