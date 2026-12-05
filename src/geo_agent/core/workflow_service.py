from __future__ import annotations

import json
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from geo_agent.core.models import WorkflowRun

STEPS = ["learn", "configure", "audit", "content", "review", "recommend"]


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
    db: Session, organization_id: str, run_id: int, step_id: str, result: dict
) -> WorkflowRun:
    run = get_workflow(db, organization_id, run_id)
    if run is None:
        raise LookupError("Workflow run not found")
    if run.status != "running":
        raise ValueError("Workflow is not running")
    if run.current_step != step_id:
        raise ValueError(f"Expected step '{run.current_step}', received '{step_id}'")
    if step_id not in STEPS:
        raise ValueError("Unknown workflow step")

    results = json.loads(run.results_json)
    results[step_id] = {
        "result": result,
        "submitted_at": datetime.now(timezone.utc).isoformat(),
    }
    run.results_json = json.dumps(results, ensure_ascii=False)
    index = STEPS.index(step_id)
    if index == len(STEPS) - 1:
        run.status = "completed"
        run.current_step = ""
    else:
        run.current_step = STEPS[index + 1]
    db.commit()
    db.refresh(run)
    return run
