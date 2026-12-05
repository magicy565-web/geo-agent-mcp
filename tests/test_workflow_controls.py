import asyncio
import json
import sys
from types import SimpleNamespace

import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session

from geo_agent.core import visibility_service
from geo_agent.core.audit_service import run_configured_site_audit
from geo_agent.core.config_service import save_config
from geo_agent.core.database import Base
from geo_agent.core.models import WorkflowRun
from geo_agent.core.review_service import get_feedback, review_workflow
from geo_agent.core.schemas import SiteConfig
from geo_agent.core.workflow_service import (
    WorkflowConflict,
    cancel_workflow,
    get_workflow,
    retry_workflow,
    start_workflow,
    submit_step,
)


@pytest.fixture
def db(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'runs.db'}")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        yield session
    engine.dispose()


def advance_to(db, run, step):
    while run.current_step != step:
        run = submit_step(
            db, "org", run.id, run.current_step, {"step": run.current_step},
            trusted_audit_result=run.current_step == "audit",
        )


def test_cancel_retry_preserves_preexisting_step_results_and_scope(db):
    original = {"learn": {"result": {"ok": True}, "submitted_at": "2026-01-01T00:00:00Z"}}
    inserted = db.execute(WorkflowRun.__table__.insert().values(
        organization_id="org", site_id="site", status="running", current_step="configure",
        results_json=json.dumps(original),
    ))
    run_id = inserted.inserted_primary_key[0]
    db.commit()
    with pytest.raises(LookupError):
        cancel_workflow(db, "other", run_id)
    with pytest.raises(ValueError, match="Only cancelled"):
        retry_workflow(db, "org", run_id)

    cancelled = cancel_workflow(db, "org", run_id)
    cancelled_at = cancelled.updated_at
    assert (cancelled.status, cancelled.current_step) == ("cancelled", "configure")
    with pytest.raises(ValueError, match="cancelled"):
        submit_step(db, "org", run_id, "configure", {})
    with pytest.raises(LookupError):
        retry_workflow(db, "other", run_id)
    assert cancel_workflow(db, "org", run_id).updated_at == cancelled_at

    retried = retry_workflow(db, "org", run_id)
    assert (retried.status, retried.current_step) == ("running", "configure")
    results = json.loads(retried.results_json)
    history = results.pop("workflow_controls")
    assert results == original
    assert [(entry["action"], entry["previous_status"]) for entry in history] == [
        ("cancel", "running"), ("retry", "cancelled"),
    ]
    assert submit_step(db, "org", run_id, "configure", {}).current_step == "audit"


@pytest.mark.parametrize("decision", ["NEEDS_REVISION", "BLOCKED"])
def test_retry_restores_review_status_and_feedback(db, decision):
    run = start_workflow(db, "org", "site")
    advance_to(db, run, "review")
    review_workflow(db, "org", run.id, decision, "Add evidence.", [])
    cancel_workflow(db, "org", run.id)
    retried = retry_workflow(db, "org", run.id)
    assert (retried.status, retried.current_step) == (decision.lower(), "content")
    assert [record["decision"] for record in get_feedback(db, "org", run.id)] == [decision]
    assert submit_step(db, "org", run.id, "content", {"revision": True}).current_step == "review"


@pytest.mark.parametrize("decision", ["PASS", "REJECTED"])
def test_terminal_runs_cannot_be_cancelled_or_retried(db, decision):
    run = start_workflow(db, "org", "site")
    advance_to(db, run, "review")
    review_workflow(db, "org", run.id, decision, "Reviewed", ["test://content"])
    if decision == "PASS":
        submit_step(db, "org", run.id, "recommend", {})
    with pytest.raises(ValueError, match="cannot be cancelled"):
        cancel_workflow(db, "org", run.id)
    with pytest.raises(ValueError, match="Only cancelled"):
        retry_workflow(db, "org", run.id)


def test_concurrent_cancel_is_idempotent(db):
    run = start_workflow(db, "org", "site")
    run_id = run.id
    with Session(db.get_bind()) as other:
        event.listen(
            db, "before_flush", lambda *_: cancel_workflow(other, "org", run_id), once=True
        )
        result = cancel_workflow(db, "org", run_id)
    assert result.status == "cancelled"
    assert len(json.loads(result.results_json)["workflow_controls"]) == 1


def test_review_conflicting_with_cancellation_rolls_back_feedback(db):
    run = start_workflow(db, "org", "site")
    advance_to(db, run, "review")
    run_id = run.id
    with Session(db.get_bind()) as other:
        event.listen(
            db, "before_flush", lambda *_: cancel_workflow(other, "org", run_id), once=True
        )
        with pytest.raises(WorkflowConflict):
            review_workflow(db, "org", run_id, "PASS", "", ["test://content"])
    assert get_feedback(db, "org", run_id) == []
    assert get_workflow(db, "org", run_id).status == "cancelled"
    assert retry_workflow(db, "org", run_id).current_step == "review"


@pytest.mark.parametrize("provider", ["audit", "visibility"])
def test_late_provider_result_after_cancel_and_retry_is_discarded(db, monkeypatch, provider):
    save_config(db, "org", SiteConfig(
        site_id="site", site_url="https://example.com", organization_name="Example",
        allowed_actions=["read", "audit"],
    ))
    run = start_workflow(db, "org", "site")
    initial_step = "audit" if provider == "audit" else "content"
    advance_to(db, run, initial_step)
    run_id = run.id

    def cancel_and_retry():
        with Session(db.get_bind()) as other:
            cancel_workflow(other, "org", run_id)
            retry_workflow(other, "org", run_id)

    if provider == "audit":
        def fake_audit(*args, **kwargs):
            cancel_and_retry()
            return SimpleNamespace(score=88)

        monkeypatch.setitem(
            sys.modules, "geo_optimizer.core.audit", SimpleNamespace(run_full_audit=fake_audit)
        )
        with pytest.raises(WorkflowConflict):
            run_configured_site_audit(db, "org", "site", run_id)
    else:
        async def fake_snapshot(days):
            cancel_and_retry()
            return {"active_property": {"website_domain": "example.com"}}

        monkeypatch.setattr(visibility_service, "fetch_visibility_snapshot", fake_snapshot)
        with pytest.raises(WorkflowConflict):
            asyncio.run(
                visibility_service.measure_visibility_for_workflow(db, "org", "site", run_id)
            )

    current = get_workflow(db, "org", run_id)
    assert (current.status, current.current_step) == ("running", initial_step)
    result_key = "audit" if provider == "audit" else "observations"
    assert result_key not in json.loads(current.results_json)
