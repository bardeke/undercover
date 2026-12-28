import pytest
from fastapi.testclient import TestClient

from agent import api, recovery
from backend.main import app
from backend.seed import seed


@pytest.fixture
def client(tmp_path, monkeypatch):
    """The agent's backend, on a fresh copy of the records."""
    monkeypatch.setenv("UNDERCOVER_DB", str(tmp_path / "undercover.db"))
    seed()
    monkeypatch.setattr(api, "client", lambda: TestClient(app, base_url=api.BASE_URL))
    return TestClient(app)


@pytest.fixture(autouse=True)
def no_waiting(monkeypatch):
    """Retry at once, so that tests of retries run fast."""
    monkeypatch.setattr(recovery, "RETRY_DELAY", 0)


@pytest.fixture(autouse=True)
def no_model_and_no_dev_backend(monkeypatch):
    """Fail a test that would call a real model or the dev backend.

    Tests run on stub models, and on the backend the `client` fixture gives them.
    """
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)

    def unreachable():
        raise RuntimeError("Tests use the client fixture, never the dev backend")

    monkeypatch.setattr(api, "client", unreachable)
