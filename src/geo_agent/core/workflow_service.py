from __future__ import annotations

import json
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlalchemy.orm.exc import StaleDataError

from geo_agent.core.models import WorkflowRun

# Review is a controlled transition, not an agent-submitted workflow step.
STEPS = ["learn", "configure", "audit", "content", "recommend"]
REVIEW_STEP = "review"
ACTIVE_STATUSES = {"running", "needs_revision", "blocked"}


class WorkflowConflict(ValueError):
    """A concurrent transition invalidated the state used by this operation."""


def commit_workflow_change(db: Session) -> None:
    try:
        db.commit()
    except StaleDataError as exc:
        db.rollback()
        raise WorkflowConflict("Workflow changed during this operation. Reload the workflow.") from exc


def _now() -> str:
    return datetime.now(UTC).isoformat()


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
    ).execution_options(populate_existing=True))


def workflow_results(run: WorkflowRun) -> dict:
    results = json.loads(run.results_json or "{}")
    if not isinstance(results, dict):
        # Invalid persisted JSON is a state error even when the caller passed a valid run.
        raise ValueError("Stored workflow results must be a JSON object")  # noqa: TRY004
    observations = results.get("observations")
    if isinstance(observations, dict) and "observation_history" not in results:
        # Older runs kept only the most recent observation. Its stable index is zero.
        results["observation_history"] = {
            kind: [entry] for kind, entry in observations.items() if isinstance(entry, dict)
        }
    return results


def cancel_workflow(db: Session, organization_id: str, run_id: int) -> WorkflowRun:
    run = get_workflow(db, organization_id, run_id)
    if run is None:
        raise LookupError("Workflow run not found")
    if run.status == "cancelled":
        return run
    if run.status not in ACTIVE_STATUSES:
        raise ValueError(f"Workflow cannot be cancelled while status is '{run.status}'")
    results = json.loads(run.results_json or "{}")
    results.setdefault("workflow_controls", []).append({
        "action": "cancel", "previous_status": run.status,
        "step": run.current_step, "timestamp": _now(),
    })
    run.results_json = json.dumps(results, ensure_ascii=False)
    run.status = "cancelled"
    try:
        commit_workflow_change(db)
    except WorkflowConflict:
        current = get_workflow(db, organization_id, run_id)
        if current is not None and current.status == "cancelled":
            return current
        raise
    db.refresh(run)
    return run


def retry_workflow(db: Session, organization_id: str, run_id: int) -> WorkflowRun:
    run = get_workflow(db, organization_id, run_id)
    if run is None:
        raise LookupError("Workflow run not found")
    if run.status != "cancelled":
        raise ValueError(f"Only cancelled workflows can be retried (current status '{run.status}')")
    results = json.loads(run.results_json or "{}")
    history = results.get("workflow_controls") or []
    last = history[-1] if history else {}
    if (
        last.get("action") != "cancel"
        or last.get("previous_status") not in ACTIVE_STATUSES
        or last.get("step") != run.current_step
    ):
        raise ValueError("Workflow has no matching cancellation to retry")
    run.status = last["previous_status"]
    history.append({
        "action": "retry", "previous_status": "cancelled",
        "step": run.current_step, "timestamp": _now(),
    })
    run.results_json = json.dumps(results, ensure_ascii=False)
    commit_workflow_change(db)
    db.refresh(run)
    return run


def submit_step(
    db: Session, organization_id: str, run_id: int, step_id: str, result: dict,
    *, trusted_audit_result: bool = False, expected_updated_at: datetime | None = None,
) -> WorkflowRun:
    run = get_workflow(db, organization_id, run_id)
    if run is None:
        raise LookupError("Workflow run not found")
    if expected_updated_at is not None and run.updated_at != expected_updated_at:
        raise WorkflowConflict("Workflow changed while the audit was running")
    if run.status not in ACTIVE_STATUSES:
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

    commit_workflow_change(db)
    db.refresh(run)
    return run


def record_observation(
    db: Session, organization_id: str, run_id: int, site_id: str,
    observation_type: str, payload: dict,
    *, expected_updated_at: datetime | None = None,
) -> WorkflowRun:
    run = get_workflow(db, organization_id, run_id)
    if run is None or run.site_id != site_id:
        raise LookupError("Workflow run was not found for this organization and site")
    if expected_updated_at is not None and run.updated_at != expected_updated_at:
        raise WorkflowConflict("Workflow changed while the observation was running")
    if run.status != "running" or run.current_step not in {"content", "review", "recommend"}:
        raise ValueError("Visibility measurement is only available after the audit step")
    if observation_type not in {"ai_visibility"}:
        raise ValueError("Unknown observation type")
    results = workflow_results(run)
    entry = {"result": payload, "observed_at": _now()}
    results.setdefault("observations", {})[observation_type] = entry
    history = results.setdefault("observation_history", {}).setdefault(observation_type, [])
    history.append(entry)
    run.results_json = json.dumps(results, ensure_ascii=False)
    commit_workflow_change(db)
    db.refresh(run)
    return run
