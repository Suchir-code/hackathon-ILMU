"""Shared pytest fixtures.

The guard fixture keeps the unit suite offline: any test that reaches the
real Supabase client without mocking it fails loudly instead of silently
depending on .env credentials and network access.
"""

import pytest


@pytest.fixture(autouse=True)
def forbid_real_supabase(monkeypatch):
    """Make core.db.get_supabase raise if called during a test.

    Tests that exercise repository code must patch either the repository
    module or get_supabase itself. The smoke test script is not affected —
    it is not collected by pytest.
    """

    def _fail():
        raise AssertionError(
            "Test hit the real Supabase client. Mock the repository layer "
            "(or app.core.db.get_supabase) so the suite stays offline."
        )

    monkeypatch.setattr("app.core.db.get_supabase", _fail)
    yield
