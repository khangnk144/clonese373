import pytest


@pytest.fixture(autouse=True)
def _auth_off_by_default(monkeypatch):
    """Existing tests exercise the no-login behaviour; auth tests pass auth_required=True."""
    monkeypatch.setenv("AUTH_REQUIRED", "0")
