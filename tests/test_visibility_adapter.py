import asyncio

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from geo_agent.core.config import settings
from geo_agent.core.config_service import save_config
from geo_agent.core.database import Base
from geo_agent.core.schemas import SiteConfig
from geo_agent.core.visibility_service import fetch_visibility_snapshot, measure_visibility_for_workflow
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


def test_visibility_measurement_rejects_wrong_limelit_property(monkeypatch):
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
            "active_property": {
                "website_domain": "different-company.com",
                "setup": {"has_answers": True},
            },
        }

    monkeypatch.setattr(visibility_service, "fetch_visibility_snapshot", fake_snapshot)
    try:
        asyncio.run(measure_visibility_for_workflow(
            db, "org-a", "default", run.id, 30
        ))
    except ValueError as exc:
        assert "does not match" in str(exc)
    else:
        raise AssertionError("a different Limelit property must not be attached to this site")


def test_visibility_measurement_stores_matching_limelit_property(monkeypatch):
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
            "active_property": {
                "website_domain": "example.com",
                "setup": {"has_answers": True},
            },
        }

    monkeypatch.setattr(visibility_service, "fetch_visibility_snapshot", fake_snapshot)
    snapshot = asyncio.run(measure_visibility_for_workflow(
        db, "org-a", "default", run.id, 30
    ))
    current = get_workflow(db, "org-a", run.id)
    assert snapshot["provider"] == "limelit-open"
    assert '"ai_visibility"' in current.results_json
