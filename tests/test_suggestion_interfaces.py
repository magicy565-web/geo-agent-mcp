import asyncio

import pytest
from fastapi.testclient import TestClient
from mcp.shared.memory import create_connected_server_and_client_session
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from geo_agent.api.app import app, db_session
from geo_agent.core.config import settings
from geo_agent.core.database import Base
from geo_agent.core.workflow_service import start_workflow, submit_step
from geo_agent.mcp import server


@pytest.fixture
def interfaces(tmp_path, monkeypatch):
    engine = create_engine(f"sqlite:///{(tmp_path / 'suggestions.db').as_posix()}")
    Base.metadata.create_all(engine)
    sessions = sessionmaker(bind=engine)

    def get_session():
        with sessions() as db:
            yield db

    monkeypatch.setitem(app.dependency_overrides, db_session, get_session)
    monkeypatch.setattr(server, "SessionLocal", sessions)
    monkeypatch.setitem(settings(), "organization_id", "org-a")
    monkeypatch.setitem(settings(), "api_token", "test-agent")
    monkeypatch.setitem(settings(), "review_token", "test-reviewer")
    try:
        with TestClient(app) as client:
            yield client, sessions
    finally:
        engine.dispose()


def test_rest_suggestions_check_agent_organization_and_step(interfaces):
    client, sessions = interfaces
    with sessions() as db:
        new_id = start_workflow(db, "org-a", "site-a").id
        foreign_id = start_workflow(db, "org-b", "site-b").id
    resource = "/api/v1/workflows/{}/recommendation-suggestions"
    assert client.get(resource.format(new_id)).status_code == 401
    client.headers["Authorization"] = "Bearer test-reviewer"
    assert client.get(resource.format(new_id)).status_code == 401
    client.headers["Authorization"] = "Bearer test-agent"
    assert client.get(resource.format(new_id)).status_code == 409
    assert client.get(resource.format(foreign_id)).status_code == 404
    assert client.get(resource.format(foreign_id + 1)).status_code == 404


def test_agent_can_preview_the_same_drafts_over_rest_and_mcp_then_submit_one(interfaces):
    client, sessions = interfaces
    audit = {
        "provider": "geo-optimizer-skill", "url": "https://example.com",
        "recommendations": ["Add a product specification page."],
    }
    with sessions() as db:
        run_id = start_workflow(db, "org-a", "site-a").id
        submit_step(db, "org-a", run_id, "learn", {})
        submit_step(db, "org-a", run_id, "configure", {})
        submit_step(db, "org-a", run_id, "audit", audit, trusted_audit_result=True)
        submit_step(db, "org-a", run_id, "content", {"draft": "Product details"})

    url = f"/api/v1/workflows/{run_id}"
    review = client.post(f"{url}/review", headers={"Authorization": "Bearer test-reviewer"},
                         json={"decision": "PASS", "evidence": ["editorial-review"]})
    assert review.is_success
    client.headers["Authorization"] = "Bearer test-agent"
    preview = client.get(f"{url}/recommendation-suggestions")
    assert preview.is_success
    draft, = preview.json()["suggestions"]
    assert draft["workflow_run_id"] == run_id
    assert draft["site_id"] == "site-a"
    assert draft["action"] == audit["recommendations"][0]
    source, pointer = draft["evidence"][0].split("#", 1)
    assert source == url
    value = client.get(source).json()
    for key in pointer.removeprefix("/").split("/"):
        value = value[int(key)] if isinstance(value, list) else value[key]
    assert value == draft["action"]

    async def call_tool():
        async with create_connected_server_and_client_session(server.mcp) as session:
            tools = await session.list_tools()
            tool = next(tool for tool in tools.tools if tool.name == "geo_suggest_recommendations")
            assert tool.annotations.readOnlyHint
            result = await session.call_tool("geo_suggest_recommendations", {"run_id": run_id})
            assert not result.isError, result.content
            return result.structuredContent

    assert asyncio.run(call_tool()) == preview.json()
    assert client.get("/api/v1/recommendations").json() == {"recommendations": []}
    submitted = client.post("/api/v1/recommendations", json=draft)
    assert submitted.is_success
    assert submitted.json()["evidence"] == draft["evidence"]
    assert submitted.json()["status"] == "pending_review"
