from __future__ import annotations

import json
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from geo_agent.core.models import WorkflowReview
from geo_agent.core.workflow_service import REVIEW_STEP, get_workflow

DECISIONS = {"PASS", "NEEDS_REVISION", "BLOCKED", "REJECTED"}


def review_workflow(
    db: Session,
    organization_id: str,
    run_id: int,
    decision: str,
    feedback: str,
    evidence: list[str],
    reviewer_label: str = "reviewer",
) -> tuple[WorkflowReview, str]:
    decision = decision.upper()
    if decision not in DECISIONS:
        raise ValueError(f"Decision must be one of: {', '.join(sorted(DECISIONS))}")
    if decision == "PASS" and not evidence:
        raise ValueError("A PASS decision requires at least one evidence reference")
    if decision != "PASS" and not feedback.strip():
        raise ValueError("Feedback is required when a review does not pass")

    run = get_workflow(db, organization_id, run_id)
    if run is None:
        raise LookupError("Workflow run not found")
    if run.status != "running" or run.current_step != REVIEW_STEP:
        raise ValueError("Workflow is not waiting for independent review")

    results = json.loads(run.results_json or "{}")
    content_entry = results.get("content", {})
    content = content_entry.get("latest") or content_entry
    if not content:
        raise ValueError("Content submission is missing; review cannot proceed")

    record = WorkflowReview(
        organization_id=organization_id,
        workflow_run_id=run_id,
        reviewed_step="content",
        decision=decision,
        reviewer_label=reviewer_label[:120],
        feedback=feedback,
        evidence_json=json.dumps(evidence, ensure_ascii=False),
    )
    db.add(record)

    if decision == "PASS":
        run.current_step = "recommend"
        run.status = "running"
    elif decision == "NEEDS_REVISION":
        run.current_step = "content"
        run.status = "needs_revision"
    elif decision == "BLOCKED":
        run.current_step = "content"
        run.status = "blocked"
    else:
        run.current_step = ""
        run.status = "rejected"

    db.commit()
    db.refresh(record)
    return record, run.status


def get_feedback(db: Session, organization_id: str, run_id: int) -> list[dict]:
    records = db.scalars(
        select(WorkflowReview)
        .where(
            WorkflowReview.organization_id == organization_id,
            WorkflowReview.workflow_run_id == run_id,
        )
        .order_by(WorkflowReview.id.desc())
    ).all()
    return [
        {
            "id": row.id,
            "reviewed_step": row.reviewed_step,
            "decision": row.decision,
            "feedback": row.feedback,
            "evidence": json.loads(row.evidence_json or "[]"),
            "reviewer": row.reviewer_label,
            "created_at": row.created_at.isoformat(),
        }
        for row in records
    ]
