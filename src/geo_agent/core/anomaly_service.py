from __future__ import annotations

import json

from sqlalchemy import select
from sqlalchemy.orm import Session

from geo_agent.core.models import AnomalyReport
from geo_agent.core.workflow_service import get_workflow

ANOMALY_DECISIONS = {"confirm", "dismiss", "resolve"}


def report_anomaly(db: Session, organization_id: str, payload: dict) -> AnomalyReport:
    run_id = payload.get("workflow_run_id")
    if run_id is not None:
        run = get_workflow(db, organization_id, run_id)
        if run is None or run.site_id != payload["site_id"]:
            raise LookupError("Related workflow run was not found for this organization and site")
    row = AnomalyReport(
        organization_id=organization_id,
        site_id=payload["site_id"],
        workflow_run_id=payload.get("workflow_run_id"),
        category=payload["category"],
        severity=payload["severity"],
        title=payload["title"],
        description=payload["description"],
        evidence_json=json.dumps(payload.get("evidence", []), ensure_ascii=False),
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


def list_anomalies(
    db: Session, organization_id: str, status: str | None = None
) -> list[AnomalyReport]:
    query = select(AnomalyReport).where(AnomalyReport.organization_id == organization_id)
    if status:
        query = query.where(AnomalyReport.status == status)
    return list(db.scalars(query.order_by(AnomalyReport.id.desc())).all())


def review_anomaly(
    db: Session, organization_id: str, anomaly_id: int, decision: str, note: str
) -> AnomalyReport:
    if decision not in ANOMALY_DECISIONS:
        raise ValueError("Decision must be confirm, dismiss or resolve")
    row = db.scalar(select(AnomalyReport).where(
        AnomalyReport.id == anomaly_id,
        AnomalyReport.organization_id == organization_id,
    ))
    if row is None:
        raise LookupError("Anomaly not found")
    if row.status != "open":
        raise ValueError("Only open anomalies can be reviewed")
    row.status = {"confirm": "confirmed", "dismiss": "dismissed", "resolve": "resolved"}[decision]
    row.review_note = note
    db.commit()
    db.refresh(row)
    return row


def anomaly_dict(row: AnomalyReport) -> dict:
    return {
        "id": row.id,
        "organization_id": row.organization_id,
        "site_id": row.site_id,
        "workflow_run_id": row.workflow_run_id,
        "category": row.category,
        "severity": row.severity,
        "title": row.title,
        "description": row.description,
        "evidence": json.loads(row.evidence_json or "[]"),
        "status": row.status,
        "review_note": row.review_note,
        "created_at": row.created_at.isoformat(),
        "updated_at": row.updated_at.isoformat(),
    }
