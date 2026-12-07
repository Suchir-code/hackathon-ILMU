"""Repository query-shape tests: PostgREST embeds many-to-one relations as a
single object (or null), not a list — the repos must handle dict, list, and
null. The endpoint tests mock the repos entirely, so these check the
translation layer itself with the Supabase client mocked."""

from unittest.mock import MagicMock, patch
from uuid import uuid4

from app.repositories import agreements as agreements_repo


def _supabase_returning(data):
    """Build a mock Supabase query chain that returns the given rows."""
    chain = MagicMock()
    chain.select.return_value = chain
    chain.eq.return_value = chain
    chain.limit.return_value = chain
    chain.order.return_value = chain
    chain.execute.return_value = MagicMock(data=data)
    return chain


def test_get_agreement_with_version_object_embed():
    # PostgREST's actual shape: many-to-one embed is a single dict (or null).
    agreement_id, version_id = str(uuid4()), str(uuid4())
    row = {
        "id": agreement_id,
        "user_id": "u",
        "status": "draft",
        "current_version_id": version_id,
        "created_at": "2026-12-02T14:30:00+00:00",
        "updated_at": "2026-12-02T14:30:00+00:00",
        "agreement_versions": {"id": version_id, "version_number": 1, "is_locked": False},
    }
    with patch.object(agreements_repo, "get_supabase") as mock_sb:
        mock_sb.return_value.table.return_value = _supabase_returning([row])
        result = agreements_repo.get_agreement_with_version(agreement_id, "u")
    assert result["current_version"] == {"id": version_id, "version_number": 1, "is_locked": False}
    assert "agreement_versions" not in result


def test_get_agreement_with_version_list_embed_is_tolerated():
    # Defensive: if the embed ever comes back as a list, take the first row.
    agreement_id, version_id = str(uuid4()), str(uuid4())
    row = {
        "id": agreement_id,
        "user_id": "u",
        "status": "draft",
        "created_at": "2026-12-02T14:30:00+00:00",
        "updated_at": "2026-12-02T14:30:00+00:00",
        "agreement_versions": [{"id": version_id, "version_number": 1}],
    }
    with patch.object(agreements_repo, "get_supabase") as mock_sb:
        mock_sb.return_value.table.return_value = _supabase_returning([row])
        result = agreements_repo.get_agreement_with_version(agreement_id, "u")
    assert result["current_version"]["id"] == version_id


def test_get_agreement_with_version_null_embed():
    agreement_id = str(uuid4())
    row = {
        "id": agreement_id,
        "user_id": "u",
        "status": "draft",
        "current_version_id": None,
        "created_at": "2026-12-02T14:30:00+00:00",
        "updated_at": "2026-12-02T14:30:00+00:00",
        "agreement_versions": None,
    }
    with patch.object(agreements_repo, "get_supabase") as mock_sb:
        mock_sb.return_value.table.return_value = _supabase_returning([row])
        result = agreements_repo.get_agreement_with_version(agreement_id, "u")
    assert result["current_version"] is None


def test_get_agreement_with_version_no_rows():
    with patch.object(agreements_repo, "get_supabase") as mock_sb:
        mock_sb.return_value.table.return_value = _supabase_returning([])
        result = agreements_repo.get_agreement_with_version(str(uuid4()), "u")
    assert result is None


def test_list_agreements_with_titles_object_embed():
    row = {
        "id": str(uuid4()),
        "status": "draft",
        "updated_at": "2026-12-02T14:30:00+00:00",
        "agreement_versions": {"job_title": "Event crew", "hiring_party": "Faiz Events"},
    }
    with patch.object(agreements_repo, "get_supabase") as mock_sb:
        mock_sb.return_value.table.return_value = _supabase_returning([row])
        summaries = agreements_repo.list_agreements_with_titles("u")
    assert summaries == [
        {
            "id": row["id"],
            "status": "draft",
            "updated_at": "2026-12-02T14:30:00+00:00",
            "job_title": "Event crew",
            "hiring_party": "Faiz Events",
        }
    ]


def test_list_agreements_with_titles_null_embed():
    row = {"id": str(uuid4()), "status": "draft", "updated_at": "t", "agreement_versions": None}
    with patch.object(agreements_repo, "get_supabase") as mock_sb:
        mock_sb.return_value.table.return_value = _supabase_returning([row])
        summaries = agreements_repo.list_agreements_with_titles("u")
    assert summaries[0]["job_title"] is None
    assert summaries[0]["hiring_party"] is None


def test_update_version_fields_filters_id_and_agreement():
    """The old version interpolated user_id into a PostgREST 'in' filter
    (unsupported). The new shape must be plain .eq filters, no .filter()."""
    version_id, agreement_id = str(uuid4()), str(uuid4())
    chain = MagicMock()
    chain.update.return_value = chain
    chain.eq.return_value = chain
    chain.execute.return_value = MagicMock(data=[{"id": version_id, "version_number": 1}])
    with patch.object(agreements_repo, "get_supabase") as mock_sb:
        mock_sb.return_value.table.return_value = chain
        result = agreements_repo.update_version_fields(
            version_id, agreement_id, {"job_title": "Crew"}
        )

    assert result["id"] == version_id
    # Exactly two eq filters — id and agreement_id — and no .filter() call.
    eq_calls = chain.eq.call_args_list
    assert len(eq_calls) == 2
    assert eq_calls[0].args == ("id", version_id)
    assert eq_calls[1].args == ("agreement_id", agreement_id)
    chain.filter.assert_not_called()
