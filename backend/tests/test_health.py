"""Verify FastAPI /api/v1/health endpoint responds cleanly."""

from fastapi.testclient import TestClient

from app.main import app


def test_health_endpoint() -> None:
    client = TestClient(app)
    resp = client.get("/api/v1/health")
    assert resp.status_code == 200
    body = resp.json()
    assert "status" in body
    assert "rag_mode" in body
    assert "audio_provider" in body
