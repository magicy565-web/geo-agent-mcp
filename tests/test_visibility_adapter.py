import asyncio

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from geo_agent.core.config import settings
from geo_agent.core.database import Base
from geo_agent.core.visibility_service import fetch_visibility_snapshot
from geo_agent.core.workflow_service import start_workflow, submit_step, record_observation, get_workflow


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
