from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_reports_ok_without_leaking_key() -> None:
    response = client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert "gemini_api_key" not in body


def test_hello_page_renders() -> None:
    response = client.get("/")
    assert response.status_code == 200
    assert "Hello from SLJ" in response.text
