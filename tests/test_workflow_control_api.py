import asyncio
import json
import sys

import pytest
from fastapi.testclient import TestClient
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from geo_agent.api.app import app, db_session
from geo_agent.core.config import settings
from geo_agent.core.database import Base


@pytest.fixture
def client(tmp_path, monkeypatch):
    engine = create_engine(f"sqlite:///{(tmp_path / 'workflows.db').as_posix()}")
    Base.metadata.create_all(engine)
    sessions = sessionmaker(bind=engine)

    def test_session():
        with sessions() as db:
            yield db

    monkeypatch.setitem(app.dependency_overrides, db_session, test_session)
    monkeypatch.setitem(settings(), "api_token", "agent-test")
    monkeypatch.setitem(settings(), "review_token", "review-test")
    monkeypatch.setitem(settings(), "organization_id", "test-org")
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        engine.dispose()


def test_cancel_and_retry_through_rest(client):
    client.headers["Authorization"] = "Bearer agent-test"
    created = client.post("/api/v1/workflows").json()
    url = f"/api/v1/workflows/{created['id']}"
    assert client.post(f"{url}/retry").status_code == 409
    assert client.post(f"{url}/steps/learn", json={"skill": "geo-review"}).is_success
    state = client.post(f"{url}/cancel").json()
    assert state == {"id": created["id"], "status": "cancelled", "current_step": "configure"}
    assert client.post(f"{url}/cancel").json() == state
    assert client.post(f"{url}/steps/configure", json={}).status_code == 409
    assert client.post(f"{url}/retry").json() == {**state, "status": "running"}
    assert client.get(url).json()["results"]["learn"]["latest"]["result"] == {"skill": "geo-review"}
    assert client.post(f"{url}/steps/configure", json={}).json()["current_step"] == "audit"


def test_controls_require_an_agent_in_the_run_organization(client, monkeypatch):
    agent = {"Authorization": "Bearer agent-test"}
    run_id = client.post("/api/v1/workflows", headers=agent).json()["id"]
    monkeypatch.setitem(settings(), "organization_id", "another-org")
    for action in ("cancel", "retry"):
        url = f"/api/v1/workflows/{run_id}/{action}"
        assert client.post(url).status_code == 401
        assert client.post(url, headers={"Authorization": "Bearer review-test"}).status_code == 401
        assert client.post(url, headers=agent).status_code == 404


def test_workflow_control_tools_over_stdio(tmp_path):
    server = StdioServerParameters(
        command=sys.executable,
        args=["-m", "geo_agent.mcp.server"],
        cwd=tmp_path,
        env={"DATABASE_URL": "sqlite:///workflow.db", "GEO_AGENT_API_TOKEN": "agent-test"},
    )

    async def exercise_tools():
        async with (
            stdio_client(server) as (reader, writer),
            ClientSession(reader, writer) as session,
        ):
            await session.initialize()
            tools = await session.list_tools()
            names = {tool.name for tool in tools.tools}
            assert {"geo_cancel_workflow", "geo_retry_workflow"} <= names

            async def call(name, arguments):
                result = await session.call_tool(name, arguments)
                assert not result.isError, result.content
                return json.loads(result.content[0].text)

            skills = await call("geo_learn", {})
            assert "geo-fundamentals" in {skill["id"] for skill in skills["skills"]}
            created = await call("geo_start_workflow", {})
            args = {"run_id": created["id"]}
            cancelled = await call("geo_cancel_workflow", args)
            assert cancelled == {**created, "status": "cancelled"}
            assert await call("geo_retry_workflow", args) == created

    asyncio.run(asyncio.wait_for(exercise_tools(), timeout=60))
