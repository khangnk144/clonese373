"""Shared builders for the UC-01 tests: app/service wired to temp stores and the fixture bank."""

from fastapi.testclient import TestClient

from agent.srs.store import SrsStore
from agent.storage import Store
from api.server import create_app
from evals.placement_fixtures import ScriptedPlacementModel, fixture_bank
from evals.placement_simulator import forbidden_keys, make_service  # noqa: F401  (re-export)

ESSAY = ("Cars make city centres noisy and dangerous, so I believe banning them would help "
         "people walk, shop and meet friends safely. Buses and bicycles can replace most car "
         "trips, and the space saved could become parks and markets for everyone in the city.")


def build(tmp_path, bank=None, model=None, service=None):
    """TestClient over the real app; the placement service uses the fixture bank."""
    service = service or make_service(tmp_path, bank or fixture_bank(),
                                      model or ScriptedPlacementModel())
    app = create_app(
        lambda: None, Store(tmp_path / "speaking.sqlite3"), tmp_path / "traces",
        allowed_hosts=["testserver"], srs_store=SrsStore(tmp_path / "srs.sqlite3"),
        placement_service_factory=lambda: service)
    return TestClient(app, raise_server_exceptions=False), service
