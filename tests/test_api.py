from types import ModuleType, SimpleNamespace

from fastapi.testclient import TestClient

from geo_agent.api.app import app
from geo_agent.core.config import settings


def test_health_is_public():
    response = TestClient(app).get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_console_is_available():
    response = TestClient(app).get("/")
    assert response.status_code == 200
    assert "<title>GEO Agent Console</title>" in response.text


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
    import sys

    monkeypatch.setitem(settings(), "api_token", "agent-secret")
    monkeypatch.setitem(settings(), "review_token", "review-secret")

    package = ModuleType("geo_optimizer")
    package.__path__ = []
    core = ModuleType("geo_optimizer.core")
    core.__path__ = []
    audit = ModuleType("geo_optimizer.core.audit")
    audit.run_full_audit = lambda url, **kwargs: SimpleNamespace(
        url=url, timestamp="2026-12-05T00:00:00Z", score=90, band="good",
        http_status=200, error=None, score_breakdown={"access": 20},
        recommendations=["Add a dedicated product specification page."],
    )
    monkeypatch.setitem(sys.modules, "geo_optimizer", package)
    monkeypatch.setitem(sys.modules, "geo_optimizer.core", core)
    monkeypatch.setitem(sys.modules, "geo_optimizer.core.audit", audit)

    client = TestClient(app)
    agent_headers = {"Authorization": "Bearer agent-secret"}
    reviewer_headers = {"Authorization": "Bearer review-secret"}

    config = {
        "site_id": "default",
        "site_url": "https://example.com",
        "organization_name": "Example Manufacturing",
        "brand_names": ["Example"],
        "products": ["Example product"],
        "target_markets": ["US"],
        "buyer_profiles": ["SME brand founders"],
        "allowed_actions": ["read", "audit"],
    }
    saved = client.put("/api/v1/config", headers=agent_headers, json={"config": config})
    assert saved.status_code == 200

    created = client.post("/api/v1/workflows", headers=agent_headers)
    assert created.status_code == 200
    run_id = created.json()["id"]

    for step in ("learn", "configure"):
        response = client.post(
            f"/api/v1/workflows/{run_id}/steps/{step}",
            headers=agent_headers,
            json={"submitted": step},
        )
        assert response.status_code == 200

    audit_result = client.post(
        "/api/v1/site-audits",
        headers=agent_headers,
        json={"site_id": "default", "workflow_run_id": run_id},
    )
    assert audit_result.status_code == 200
    assert audit_result.json()["provider"] == "geo-optimizer-skill"

    content = client.post(
        f"/api/v1/workflows/{run_id}/steps/content",
        headers=agent_headers,
        json={"draft": "A factual product page with supporting evidence."},
    )
    assert content.status_code == 200
    assert content.json()["current_step"] == "review"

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
