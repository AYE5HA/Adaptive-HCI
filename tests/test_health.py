from fastapi.testclient import TestClient

from app.main import app


def test_health_reports_default_mock_mode() -> None:
    response = TestClient(app).get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "provider": "mock"}


def test_home_labels_mock_mode() -> None:
    response = TestClient(app).get("/")
    assert response.status_code == 200
    assert "DEMO / SIMULATED" in response.text