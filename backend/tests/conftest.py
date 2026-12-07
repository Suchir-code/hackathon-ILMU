"""Shared pytest fixtures.

The guard fixture keeps the unit suite offline: any test that reaches the
real Supabase client without mocking it fails loudly instead of silently
depending on .env credentials and network access.
"""

import importlib
import pkgutil

import pytest


def _supabase_holders():
    """Every module whose get_supabase must be neutralised.

    repositories/* import get_supabase *by name*, so patching
    app.core.db.get_supabase alone doesn't affect them — each module's own
    reference is patched too.
    """
    modules = ["app.core.db"]
    import app.repositories as repositories_pkg

    for module_info in pkgutil.iter_modules(repositories_pkg.__path__):
        modules.append(f"app.repositories.{module_info.name}")
    return modules


@pytest.fixture(autouse=True)
def forbid_real_supabase(monkeypatch):
    """Make get_supabase raise if called during a test, wherever it's used.

    Tests that exercise repository code must patch either the repository
    module or get_supabase itself. The smoke test script is not affected —
    it is not collected by pytest.
    """

    def _fail():
        raise AssertionError(
            "Test hit the real Supabase client. Mock the repository layer "
            "(or app.core.db.get_supabase) so the suite stays offline."
        )

    for module_name in _supabase_holders():
        module = importlib.import_module(module_name)
        if hasattr(module, "get_supabase"):
            monkeypatch.setattr(module, "get_supabase", _fail)
    yield


@pytest.fixture(autouse=True)
def _forget_clarification_drafts():
    """Drafts are remembered in memory to save AI calls; tests start clean."""
    from app.services import clarification

    clarification._DRAFTS.clear()
    yield
    clarification._DRAFTS.clear()
