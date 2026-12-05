import asyncio
import json
from functools import partial

import httpx
import pytest
from mcp.server.fastmcp import FastMCP
from mcp.types import CallToolResult, TextContent
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from geo_agent.core.config import settings
from geo_agent.core.config_service import save_config
from geo_agent.core.database import Base
from geo_agent.core.schemas import SiteConfig
from geo_agent.core.visibility_service import (
    fetch_visibility_snapshot,
    measure_visibility_for_workflow,
)
from geo_agent.core.workflow_service import (
    get_workflow,
    record_observation,
    start_workflow,
    submit_step,
)


def make_session():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine, expire_on_commit=False)()


def test_visibility_adapter_requires_limelit_connection(monkeypatch):
    monkeypatch.setitem(settings(), "limelit_mcp_url", "")
    monkeypatch.setitem(settings(), "limelit_mcp_token", "")
    try:
        asyncio.run(fetch_visibility_snapshot())
    except RuntimeError as exc:
        assert "LIMELIT_MCP_URL" in str(exc)
    else:
        raise AssertionError("missing Limelit credentials should be explicit")


@pytest.mark.parametrize(("structured", "fail_targets"), [(True, False), (False, False), (True, True)])
def test_streamable_http_visibility_snapshot(monkeypatch, structured, fail_targets):
    from geo_agent.core import visibility_service

    server = FastMCP("offline-limelit", stateless_http=True, json_response=True)
    targets = [{"engine": "chatgpt", "access": "scraped"}]

    @server.tool()
    def get_active_property() -> CallToolResult:
        active = {"website_domain": "example.com", "setup": {"has_answers": False}}
        return CallToolResult(
            content=[TextContent(type="text", text=json.dumps(active))],
            structuredContent=active if structured else None,
        )

    @server.tool()
    def list_targets() -> dict:
        if fail_targets:
            raise ValueError("target list unavailable")
        return {"targets": targets}

    app = server.streamable_http_app()

    async def authenticated_app(scope, receive, send):
        assert dict(scope["headers"])[b"authorization"] == b"Bearer local-test-token"
        await app(scope, receive, send)

    monkeypatch.setattr(
        visibility_service, "AsyncClient",
        partial(httpx.AsyncClient, transport=httpx.ASGITransport(app=authenticated_app)),
    )
    monkeypatch.setitem(settings(), "limelit_mcp_url", "http://127.0.0.1:8000/mcp")
    monkeypatch.setitem(settings(), "limelit_mcp_token", "local-test-token")

    async def check():
        async with server.session_manager.run():
            if fail_targets:
                with pytest.raises(RuntimeError, match="list_targets.*target list unavailable"):
                    await fetch_visibility_snapshot(7)
            else:
                snapshot = await fetch_visibility_snapshot(7)
                assert snapshot["active_property"]["website_domain"] == "example.com"
                assert snapshot["targets"] == {"targets": targets}
                assert snapshot["data_state"] == "no_answers"
                assert "overview" not in snapshot

    asyncio.run(check())


def test_visibility_observation_is_stored_on_workflow():
    db = make_session()
    run = start_workflow(db, "org-a", "site-a")
    run = submit_step(db, "org-a", run.id, "learn", {})
    run = submit_step(db, "org-a", run.id, "configure", {})
    run = submit_step(db, "org-a", run.id, "audit", {"score": 80}, trusted_audit_result=True)
    payload = {
        "provider": "limelit-open",
        "window_days": 30,
        "targets": [{"engine": "chatgpt", "access": "scraped"}],
        "measurement_note": "API and scraped observations remain separate.",
    }
    record_observation(db, "org-a", run.id, "site-a", "ai_visibility", payload)
    current = get_workflow(db, "org-a", run.id)
    assert current.current_step == "content"
    assert '"limelit-open"' in current.results_json


def test_existing_observation_keeps_its_evidence_index_after_remeasurement():
    from geo_agent.core.workflow_service import workflow_results

    db = make_session()
    run = start_workflow(db, "org-a", "site-a")
    for step in ("learn", "configure", "audit"):
        submit_step(db, "org-a", run.id, step, {}, trusted_audit_result=step == "audit")
    previous = {"observed_at": "2026-10-01T10:00:00Z", "result": {"window_days": 30}}
    legacy_json = json.dumps({"observations": {"ai_visibility": previous}})
    run.results_json = legacy_json
    db.commit()
    assert workflow_results(run)["observation_history"]["ai_visibility"] == [previous]
    assert run.results_json == legacy_json

    for days in (7, 90):
        record_observation(db, "org-a", run.id, "site-a", "ai_visibility", {"window_days": days})
    db.expire_all()
    results = workflow_results(get_workflow(db, "org-a", run.id))
    history = results["observation_history"]["ai_visibility"]
    assert history[0] == previous
    assert [entry["result"]["window_days"] for entry in history] == [30, 7, 90]
    assert results["observations"]["ai_visibility"] == history[-1]


@pytest.mark.parametrize(
    ("active", "error"),
    [
        ({"website_domain": "different-company.com", "setup": {"has_answers": True}}, "does not match"),
        ({"website_domain": "https://", "setup": {"has_answers": True}}, "does not match"),
        ({"setup": {"has_answers": True}}, "identifiable property domain"),
        ({"text": "property unavailable"}, "identifiable property domain"),
    ],
)
def test_visibility_measurement_rejects_unverified_limelit_property(monkeypatch, active, error):
    from geo_agent.core import visibility_service

    db = make_session()
    config = SiteConfig(
        site_url="https://example.com",
        organization_name="Example",
        allowed_actions=["read", "audit"],
    )
    save_config(db, "org-a", config)
    run = start_workflow(db, "org-a", "default")
    for step in ("learn", "configure"):
        run = submit_step(db, "org-a", run.id, step, {"ok": True})
    run = submit_step(
        db, "org-a", run.id, "audit", {"score": 80},
        trusted_audit_result=True,
    )

    async def fake_snapshot(days=30):
        return {
            "provider": "limelit-open",
            "active_property": active,
        }

    monkeypatch.setattr(visibility_service, "fetch_visibility_snapshot", fake_snapshot)
    with pytest.raises(ValueError, match=error):
        asyncio.run(measure_visibility_for_workflow(
            db, "org-a", "default", run.id, 30
        ))
    assert '"ai_visibility"' not in get_workflow(db, "org-a", run.id).results_json


@pytest.mark.parametrize(
    "active",
    [
        {"website_domain": "example.com", "setup": {"has_answers": True}},
        {"setup": {"has_answers": False, "data_state": "unconfigured"}},
    ],
)
def test_visibility_measurement_stores_matching_or_unconfigured_property(monkeypatch, active):
    from geo_agent.core import visibility_service

    db = make_session()
    config = SiteConfig(
        site_url="https://www.example.com",
        organization_name="Example",
        allowed_actions=["read", "audit"],
    )
    save_config(db, "org-a", config)
    run = start_workflow(db, "org-a", "default")
    for step in ("learn", "configure"):
        run = submit_step(db, "org-a", run.id, step, {"ok": True})
    run = submit_step(
        db, "org-a", run.id, "audit", {"score": 80},
        trusted_audit_result=True,
    )

    async def fake_snapshot(days=30):
        return {
            "provider": "limelit-open",
            "active_property": active,
        }

    monkeypatch.setattr(visibility_service, "fetch_visibility_snapshot", fake_snapshot)
    snapshot = asyncio.run(measure_visibility_for_workflow(
        db, "org-a", "default", run.id, 30
    ))
    current = get_workflow(db, "org-a", run.id)
    assert snapshot["provider"] == "limelit-open"
    assert '"ai_visibility"' in current.results_json
