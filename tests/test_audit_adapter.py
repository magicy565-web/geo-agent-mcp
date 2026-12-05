from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from geo_agent.core.config_service import save_config
from geo_agent.core.database import Base
from geo_agent.core.schemas import SiteConfig
from geo_agent.core.workflow_service import start_workflow, submit_step
from geo_agent.core.audit_service import run_configured_site_audit


def make_session():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine, expire_on_commit=False)()


def test_audit_requires_explicit_site_permission():
    db = make_session()
    config = SiteConfig(
        site_url="https://example.com",
        organization_name="Example",
        allowed_actions=["read"],
    )
    save_config(db, "org-a", config)
    run = start_workflow(db, "org-a", "default")
    for step in ("learn", "configure"):
        run = submit_step(db, "org-a", run.id, step, {"ok": True})

    try:
        run_configured_site_audit(db, "org-a", "default", run.id)
    except PermissionError as exc:
        assert "does not allow" in str(exc)
    else:
        raise AssertionError("audit should be blocked without explicit permission")


def test_audit_requires_workflow_to_be_at_audit_step():
    db = make_session()
    config = SiteConfig(
        site_url="https://example.com",
        organization_name="Example",
        allowed_actions=["read", "audit"],
    )
    save_config(db, "org-a", config)
    run = start_workflow(db, "org-a", "default")

    try:
        run_configured_site_audit(db, "org-a", "default", run.id)
    except ValueError as exc:
        assert "audit step" in str(exc)
    else:
        raise AssertionError("audit should only run at the audit workflow step")


def test_missing_geo_optimizer_dependency_is_reported(monkeypatch):
    import sys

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
    monkeypatch.setitem(sys.modules, "geo_optimizer", None)

    try:
        run_configured_site_audit(db, "org-a", "default", run.id)
    except RuntimeError as exc:
        assert "geo-agent-mcp[geo-audit]" in str(exc)
    else:
        raise AssertionError("missing optional audit dependency should be explicit")


def test_agent_cannot_forge_audit_step_submission():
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

    try:
        submit_step(db, "org-a", run.id, "audit", {"score": 100})
    except ValueError as exc:
        assert "geo_run_site_audit" in str(exc)
    else:
        raise AssertionError("agents must not forge audit results")


def test_failed_geo_optimizer_audit_does_not_advance_workflow(monkeypatch):
    import sys
    from types import ModuleType, SimpleNamespace

    package = ModuleType("geo_optimizer")
    package.__path__ = []
    core = ModuleType("geo_optimizer.core")
    core.__path__ = []
    audit_module = ModuleType("geo_optimizer.core.audit")
    audit_module.run_full_audit = lambda *args, **kwargs: SimpleNamespace(
        url="https://example.com",
        error="Connection timed out",
    )
    monkeypatch.setitem(sys.modules, "geo_optimizer", package)
    monkeypatch.setitem(sys.modules, "geo_optimizer.core", core)
    monkeypatch.setitem(sys.modules, "geo_optimizer.core.audit", audit_module)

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

    try:
        run_configured_site_audit(db, "org-a", "default", run.id)
    except RuntimeError as exc:
        assert "could not complete" in str(exc)
    else:
        raise AssertionError("failed upstream audit must not advance the workflow")

    assert run.current_step == "audit"
