import pytest
from fastapi.testclient import TestClient

from agent import main
from backend.main import app
from backend.seed import seed


@pytest.fixture
def client(tmp_path, monkeypatch):
    """The agent's backend, on a fresh copy of the records."""
    monkeypatch.setenv("UNDERCOVER_DB", str(tmp_path / "undercover.db"))
    seed()
    monkeypatch.setattr(main, "backend", lambda: TestClient(app))
    return TestClient(app)


@pytest.fixture(autouse=True)
def no_waiting(monkeypatch):
    """Retry at once, so that tests of retries run fast."""
    monkeypatch.setattr(main, "RETRY_DELAY", 0)
