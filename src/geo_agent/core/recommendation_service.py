from __future__ import annotations

import json

from sqlalchemy import select
from sqlalchemy.orm import Session

from geo_agent.core.models import Recommendation
from geo_agent.core.workflow_service import get_workflow


def create_recommendation(
    db: Session, organization_id: str, payload: dict
) -> Recommendation:
    evidence = payload.get("evidence") or []
    if not evidence:
        raise ValueError("At least one evidence reference is required")
    run_id = payload.get("workflow_run_id")
    if run_id is None:
        raise ValueError("A recommendation must be linked to a workflow run")
    run = get_workflow(db, organization_id, run_id)
    if run is None or run.site_id != payload["site_id"]:
        raise LookupError("Related workflow run was not found for this organization and site")
    if run.status != "running" or run.current_step != "recommend":
        raise ValueError("Recommendations can only be created after the workflow review passes")
    row = Recommendation(
        organization_id=organization_id,
        site_id=payload["site_id"],
        workflow_run_id=payload.get("workflow_run_id"),
        title=payload["title"],
        problem=payload["problem"],
        action=payload["action"],
        evidence_json=json.dumps(evidence, ensure_ascii=False),
        acceptance_criteria=payload["acceptance_criteria"],
        priority=payload["priority"],
        risk=payload["risk"],
        status="pending_review",
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


def list_recommendations(
    db: Session, organization_id: str, status: str | None = None
) -> list[Recommendation]:
    query = select(Recommendation).where(
        Recommendation.organization_id == organization_id
    )
    if status:
        query = query.where(Recommendation.status == status)
    return list(db.scalars(query.order_by(Recommendation.id.desc())).all())


def decide_recommendation(
    db: Session, organization_id: str, recommendation_id: int,
    decision: str, note: str
) -> Recommendation:
    if decision not in {"approve", "reject"}:
        raise ValueError("Decision must be approve or reject")
    row = db.scalar(select(Recommendation).where(
        Recommendation.id == recommendation_id,
        Recommendation.organization_id == organization_id,
    ))
    if row is None:
        raise LookupError("Recommendation not found")
    if row.status != "pending_review":
        raise ValueError("Only pending recommendations can be reviewed")
    row.status = "approved" if decision == "approve" else "rejected"
    row.decision_note = note
    db.commit()
    db.refresh(row)
    return row


def recommendation_dict(row: Recommendation) -> dict:
    return {
        "id": row.id,
        "organization_id": row.organization_id,
        "site_id": row.site_id,
        "workflow_run_id": row.workflow_run_id,
        "title": row.title,
        "problem": row.problem,
        "action": row.action,
        "evidence": json.loads(row.evidence_json or "[]"),
        "acceptance_criteria": row.acceptance_criteria,
        "priority": row.priority,
        "risk": row.risk,
        "status": row.status,
        "decision_note": row.decision_note,
        "created_at": row.created_at.isoformat(),
        "updated_at": row.updated_at.isoformat(),
    }
