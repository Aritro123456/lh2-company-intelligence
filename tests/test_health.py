from fastapi.testclient import TestClient

from app.main import app


def test_health(monkeypatch):
    monkeypatch.setenv("SHEET_URL", "")
    monkeypatch.setenv("SHEET_ID", "")
    with TestClient(app) as client:
        response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}

def test_dashboard_is_readable():
    response = TestClient(app).get("/")
    assert response.status_code == 200
    assert "Run pipeline" in response.text
