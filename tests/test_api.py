from fastapi.testclient import TestClient

from geo_agent.api.app import app
from geo_agent.core.config import settings


def test_health_is_public():
    response = TestClient(app).get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_api_requires_token(monkeypatch):
    monkeypatch.setitem(settings(), "api_token", "test-secret")
    client = TestClient(app)
    assert client.get("/api/v1/skills").status_code == 401
    assert client.get(
        "/api/v1/skills", headers={"Authorization": "Bearer test-secret"}
    ).status_code == 200


def test_skill_not_found(monkeypatch):
    monkeypatch.setitem(settings(), "api_token", "test-secret")
    response = TestClient(app).get(
        "/api/v1/skills/not-a-real-skill",
        headers={"Authorization": "Bearer test-secret"},
    )
    assert response.status_code == 404
