from __future__ import annotations

import json
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from geo_agent.core.models import WorkflowRun

# Review is a controlled transition, not an agent-submitted workflow step.
STEPS = ["learn", "configure", "audit", "content", "recommend"]
REVIEW_STEP = "review"


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def start_workflow(db: Session, organization_id: str, site_id: str) -> WorkflowRun:
    run = WorkflowRun(
        organization_id=organization_id,
        site_id=site_id,
        workflow_id="standard-geo",
        status="running",
        current_step=STEPS[0],
        results_json="{}",
    )
    db.add(run)
    db.commit()
    db.refresh(run)
    return run


def get_workflow(db: Session, organization_id: str, run_id: int) -> WorkflowRun | None:
    return db.scalar(select(WorkflowRun).where(
        WorkflowRun.id == run_id,
        WorkflowRun.organization_id == organization_id,
    ))


def submit_step(
    db: Session, organization_id: str, run_id: int, step_id: str, result: dict,
    *, trusted_audit_result: bool = False,
) -> WorkflowRun:
    run = get_workflow(db, organization_id, run_id)
    if run is None:
        raise LookupError("Workflow run not found")
    if run.status not in {"running", "needs_revision", "blocked"}:
        raise ValueError(f"Workflow cannot accept submissions while status is '{run.status}'")
    if run.current_step != step_id:
        raise ValueError(f"Expected step '{run.current_step}', received '{step_id}'")
    if step_id not in STEPS:
        raise ValueError("Unknown workflow step; review is performed through the reviewer endpoint")
    if step_id == "audit" and not trusted_audit_result:
        raise ValueError("Submit audit results through geo_run_site_audit; direct audit submissions are disabled")

    results = json.loads(run.results_json or "{}")
    entry = results.setdefault(step_id, {"submissions": []})
    submission = {"result": result, "submitted_at": _now()}
    entry.setdefault("submissions", []).append(submission)
    entry["latest"] = submission
    run.results_json = json.dumps(results, ensure_ascii=False)

    run.status = "running"
    if step_id == "recommend":
        run.status = "completed"
        run.current_step = ""
    elif step_id == "content":
        run.current_step = REVIEW_STEP
    else:
        run.current_step = STEPS[STEPS.index(step_id) + 1]

    db.commit()
    db.refresh(run)
    return run


def record_observation(
    db: Session, organization_id: str, run_id: int, site_id: str,
    observation_type: str, payload: dict,
) -> WorkflowRun:
    run = get_workflow(db, organization_id, run_id)
    if run is None or run.site_id != site_id:
        raise LookupError("Workflow run was not found for this organization and site")
    if run.status != "running" or run.current_step not in {"content", "review", "recommend"}:
        raise ValueError("Visibility measurement is only available after the audit step")
    if observation_type not in {"ai_visibility"}:
        raise ValueError("Unknown observation type")
    results = json.loads(run.results_json or "{}")
    observations = results.setdefault("observations", {})
    observations[observation_type] = {
        "result": payload,
        "observed_at": _now(),
    }
    run.results_json = json.dumps(results, ensure_ascii=False)
    db.commit()
    db.refresh(run)
    return run
