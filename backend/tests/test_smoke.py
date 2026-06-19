from fastapi.testclient import TestClient

from main import app


def test_app_mounts_expected_routes():
    schema = app.openapi()

    assert app.title == "RDO Suape API"
    assert "/health" in schema["paths"]
    assert "/auth/login" in schema["paths"]
    assert "/obras" in schema["paths"]


def test_health_endpoint_without_lifespan():
    with TestClient(app, raise_server_exceptions=True) as client:
        response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
