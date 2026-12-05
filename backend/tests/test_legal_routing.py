"""Legal routing rules: the Act 872 scope matrix.

Rules under test:
  part_time_employee + peninsular_labuan      -> employment_act
  part_time_employee + sabah/sarawak/unknown  -> general
  per_job + citizen + platform                -> gig_workers_act
  per_job + citizen + Schedule category       -> gig_workers_act
  everything else (incl. unknown/null)        -> general
"""

from pathlib import Path

import pytest

from app.services import legal_routing
from app.services.legal_routing import DISCLAIMER, route_law, route_worker

FIXTURE_PATH = Path(__file__).parent / "fixtures" / "legal_rights.yaml"
PRODUCTION_PATH = Path(legal_routing.__file__).parent.parent / "core" / "legal_rights.yaml"


def _use_rights_file(monkeypatch, path):
    monkeypatch.setattr(legal_routing, "LEGAL_RIGHTS_PATH", path)
    legal_routing._load_rights_config.cache_clear()


@pytest.fixture
def fixture_rights(monkeypatch):
    """Load the test YAML (with verified items) instead of the production one."""
    _use_rights_file(monkeypatch, FIXTURE_PATH)
    yield
    legal_routing._load_rights_config.cache_clear()


@pytest.fixture
def production_rights(monkeypatch):
    """Load the real production YAML (all items verified: false)."""
    _use_rights_file(monkeypatch, PRODUCTION_PATH)
    yield
    legal_routing._load_rights_config.cache_clear()


# --- Route matrix --------------------------------------------------------------


@pytest.mark.parametrize(
    "is_citizen_pr,worker_type,via_platform,service_category,work_region,expected",
    [
        # part-time employee: Employment Act 1955 covers Peninsular + Labuan only
        (True, "part_time_employee", None, None, "peninsular_labuan", "employment_act"),
        (False, "part_time_employee", None, None, "peninsular_labuan", "employment_act"),
        (True, "part_time_employee", None, None, "sabah", "general"),
        (False, "part_time_employee", None, None, "sarawak", "general"),
        (True, "part_time_employee", None, None, None, "general"),  # region unknown
        # per_job + citizen + platform -> gig_workers_act
        (True, "per_job", True, None, None, "gig_workers_act"),
        (True, "per_job", True, None, "sabah", "gig_workers_act"),  # region irrelevant for Act 872
        # per_job + citizen + Schedule category -> gig_workers_act
        (True, "per_job", False, "photography_videography", None, "gig_workers_act"),
        (True, "per_job", None, "prenatal_postnatal_care", None, "gig_workers_act"),
        # "other" is NOT in the Schedule -> general
        (True, "per_job", False, "other", None, "general"),
        (True, "per_job", None, "other", None, "general"),
        # non-platform work NOT in the Schedule -> general
        (True, "per_job", False, None, None, "general"),
        (True, "per_job", None, None, None, "general"),  # no scope info at all
        # non-citizen per-job -> general
        (False, "per_job", True, None, None, "general"),
        (None, "per_job", True, "music", None, "general"),  # citizenship unknown
        # unknown worker type -> general
        (True, None, True, "music", "peninsular_labuan", "general"),
        (None, None, None, None, None, "general"),
    ],
)
def test_route_law_matrix(
    is_citizen_pr, worker_type, via_platform, service_category, work_region, expected
):
    assert (
        route_law(
            is_citizen_pr,
            worker_type,
            via_platform=via_platform,
            service_category=service_category,
            work_region=work_region,
        )
        == expected
    )


# --- Spec scenarios ------------------------------------------------------------


def test_non_platform_event_crew_citizen_is_general():
    # Event crew is not in the Act 872 Schedule and not platform work.
    assert route_law(True, "per_job", via_platform=False, service_category=None) == "general"


def test_platform_rider_citizen_is_gig():
    assert route_law(True, "per_job", via_platform=True) == "gig_workers_act"


def test_other_category_non_platform_is_general():
    """'other' is a valid profile value but is NOT in the Act 872 Schedule."""
    assert route_law(True, "per_job", via_platform=False, service_category="other") == "general"


def test_other_category_platform_is_gig():
    """Platform work routes to gig regardless of the category."""
    assert (
        route_law(True, "per_job", via_platform=True, service_category="other") == "gig_workers_act"
    )


def test_non_platform_photographer_citizen_is_gig():
    # photography_videography is an Act 872 Schedule category.
    assert (
        route_law(True, "per_job", via_platform=False, service_category="photography_videography")
        == "gig_workers_act"
    )


def test_foreign_per_job_is_general():
    assert route_law(False, "per_job", via_platform=True) == "general"


def test_part_time_sabah_is_general():
    assert route_law(True, "part_time_employee", work_region="sabah") == "general"


def test_part_time_selangor_is_employment_act():
    # Selangor is in Peninsular Malaysia.
    assert (
        route_law(True, "part_time_employee", work_region="peninsular_labuan") == "employment_act"
    )


def test_null_answers_are_general():
    assert route_law(None, None) == "general"


# --- Result shape --------------------------------------------------------------


@pytest.mark.parametrize(
    "profile,expected_routing",
    [
        (
            {"is_citizen_pr": True, "worker_type": "per_job", "via_platform": True},
            "gig_workers_act",
        ),
        (
            {
                "is_citizen_pr": True,
                "worker_type": "part_time_employee",
                "work_region": "peninsular_labuan",
            },
            "employment_act",
        ),
        ({"is_citizen_pr": None, "worker_type": None}, "general"),
    ],
)
def test_route_worker_result_shape(fixture_rights, profile, expected_routing):
    result = route_worker(**profile)
    assert result.routing == expected_routing
    assert result.disclaimer == DISCLAIMER
    assert result.reason  # always present, non-empty
    for item in result.rights:
        assert item.law
        assert isinstance(item.title, str)
        assert isinstance(item.summary, str)
        assert item.source_name
        assert item.source_url.startswith("http")


def test_disclaimer_text():
    assert DISCLAIMER == "General information, not legal advice."


def test_only_verified_items_returned(fixture_rights):
    result = route_worker(True, "per_job", via_platform=True)
    assert len(result.rights) == 1  # the unverified gig item is filtered out
    assert result.rights[0].verified is True
    assert result.rights[0].law == "Gig Workers Act (test)"


def test_production_yaml_returns_verified_rights(production_rights):
    # The production YAML is now verified: every route returns non-empty
    # rights, each item fully cited, alongside routing/reason/disclaimer.
    for profile in [
        {"is_citizen_pr": True, "worker_type": "per_job", "via_platform": True},
        {
            "is_citizen_pr": True,
            "worker_type": "part_time_employee",
            "work_region": "peninsular_labuan",
        },
        {"is_citizen_pr": None, "worker_type": None},
    ]:
        result = route_worker(**profile)
        assert result.routing in ("gig_workers_act", "employment_act", "general")
        assert result.rights, f"no rights returned for {profile}"
        for item in result.rights:
            assert item.law
            assert item.title
            assert item.summary
            assert item.source_name
            assert item.source_url.startswith("https://")
        assert result.disclaimer == DISCLAIMER
        assert result.reason


def test_reasons_match_routing():
    cases = [
        ({"is_citizen_pr": True, "worker_type": "per_job", "via_platform": True}, "Platform work"),
        (
            {"is_citizen_pr": True, "worker_type": "per_job", "service_category": "music"},
            "Schedule",
        ),
        (
            {
                "is_citizen_pr": True,
                "worker_type": "part_time_employee",
                "work_region": "peninsular_labuan",
            },
            "Employment Act 1955",
        ),
        ({"is_citizen_pr": True, "worker_type": "per_job"}, "Act 872 Schedule"),
        (
            {"is_citizen_pr": False, "worker_type": "per_job", "via_platform": True},
            "citizens and PRs",
        ),
        (
            {"is_citizen_pr": True, "worker_type": "part_time_employee", "work_region": "sabah"},
            "Sabah",
        ),
        ({"is_citizen_pr": None, "worker_type": None}, "Not enough information"),
    ]
    for profile, fragment in cases:
        result = route_worker(**profile)
        assert fragment in result.reason, (profile, result.reason)


def test_missing_yaml_key_yields_empty_rights(monkeypatch):
    monkeypatch.setattr(legal_routing, "_load_rights_config", lambda: {})
    result = route_worker(True, "per_job", via_platform=True)
    assert result.routing == "gig_workers_act"
    assert result.rights == []
