from fastapi.testclient import TestClient

from backend.main import app
from backend.tests import calls

client = TestClient(app)


def test_health():
    response = calls.health(client)
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
