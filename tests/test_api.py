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


def test_review_endpoint_requires_separate_reviewer_token(monkeypatch):
    monkeypatch.setitem(settings(), "api_token", "agent-secret")
    monkeypatch.setitem(settings(), "review_token", "review-secret")
    client = TestClient(app)
    agent_headers = {"Authorization": "Bearer agent-secret"}
    reviewer_headers = {"Authorization": "Bearer review-secret"}

    created = client.post("/api/v1/workflows", headers=agent_headers)
    assert created.status_code == 200
    run_id = created.json()["id"]

    for step in ("learn", "configure", "audit", "content"):
        response = client.post(
            f"/api/v1/workflows/{run_id}/steps/{step}",
            headers=agent_headers,
            json={"submitted": step},
        )
        assert response.status_code == 200

    review_payload = {
        "decision": "PASS",
        "feedback": "Reviewed and accepted.",
        "evidence": ["https://example.com/evidence"],
        "reviewer_label": "independent-reviewer",
    }
    denied = client.post(
        f"/api/v1/workflows/{run_id}/review",
        headers=agent_headers,
        json=review_payload,
    )
    assert denied.status_code == 401

    accepted = client.post(
        f"/api/v1/workflows/{run_id}/review",
        headers=reviewer_headers,
        json=review_payload,
    )
    assert accepted.status_code == 200
    assert accepted.json()["workflow_status"] == "running"

    feedback = client.get(
        f"/api/v1/workflows/{run_id}/feedback", headers=agent_headers
    )
    assert feedback.status_code == 200
    assert feedback.json()["feedback"][0]["decision"] == "PASS"


def test_reviewer_token_must_differ_from_agent_token(monkeypatch):
    monkeypatch.setitem(settings(), "api_token", "same-secret")
    monkeypatch.setitem(settings(), "review_token", "same-secret")
    response = TestClient(app).post(
        "/api/v1/workflows/1/review",
        headers={"Authorization": "Bearer same-secret"},
        json={"decision": "PASS", "evidence": ["https://example.com/evidence"]},
    )
    assert response.status_code == 503
