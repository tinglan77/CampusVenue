from fastapi.testclient import TestClient

from app.api.v1 import health
from app.main import app

client = TestClient(app)


def test_health_check_returns_ok() -> None:
    response = client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert response.json()["service"] == "campus-venue-api"


def test_database_health_returns_ok_when_connection_is_available(monkeypatch) -> None:
    monkeypatch.setattr(health, "check_database_connection", lambda: None)

    response = client.get("/api/v1/health/db")

    assert response.status_code == 200
    assert response.json()["database"] == "connected"


def test_database_health_hides_connection_error_details(monkeypatch) -> None:
    def fail_to_connect() -> None:
        raise RuntimeError("secret-password-in-driver-error")

    monkeypatch.setattr(health, "check_database_connection", fail_to_connect)

    response = client.get("/api/v1/health/db")

    assert response.status_code == 503
    assert response.json()["database"] == "unavailable"
    assert "secret-password-in-driver-error" not in response.text

