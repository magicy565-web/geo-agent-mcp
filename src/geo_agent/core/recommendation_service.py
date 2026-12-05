from __future__ import annotations

import json

from sqlalchemy import select
from sqlalchemy.orm import Session

from geo_agent.core.models import Recommendation, WorkflowRun
from geo_agent.core.visibility_recommendations import visibility_drafts
from geo_agent.core.workflow_service import get_workflow, workflow_results


def _require_recommendation_step(run: WorkflowRun) -> None:
    if run.status != "running" or run.current_step != "recommend":
        raise ValueError("The workflow must be at the recommendation step after its review passes")


def _audit_drafts(run: WorkflowRun, entry: object) -> list[dict]:
    if not isinstance(entry, dict):
        return []
    submission = entry.get("latest", entry)
    pointer = "/results/audit/latest" if "latest" in entry else "/results/audit"
    history = entry.get("submissions")
    if isinstance(history, list) and history and ("latest" not in entry or history[-1] == submission):
        submission = history[-1]
        pointer = f"/results/audit/submissions/{len(history) - 1}"

    result = submission.get("result") if isinstance(submission, dict) else None
    if not isinstance(result, dict) or result.get("error"):
        return []
    if result.get("provider", "geo-optimizer-skill") != "geo-optimizer-skill":
        return []
    findings = result.get("recommendations")
    if not isinstance(findings, list):
        return []

    drafts = []
    seen = set()
    for index, finding in enumerate(findings):
        if not isinstance(finding, str):
            continue
        action = finding.strip()
        if not action or len(action) > 5000 or "\x00" in action:
            continue
        title = " ".join(action.split())
        key = title.casefold()
        if key in seen:
            continue
        seen.add(key)
        drafts.append({
            "site_id": run.site_id,
            "workflow_run_id": run.id,
            "title": title if len(title) <= 240 else title[:239].rstrip() + "…",
            "problem": f"The saved site audit flagged this item for {run.site_id}.",
            "action": action,
            "evidence": [f"/api/v1/workflows/{run.id}#{pointer}/result/recommendations/{index}"],
            "acceptance_criteria": (
                "Attach a successful follow-up audit of the same URL and identify "
                "the check or page change that resolves the cited finding."
            ),
            "priority": "medium",
            "risk": "medium",
        })
        # GEO Optimizer returns recommendations in priority order.
        if len(drafts) == 10:
            break
    return drafts


def suggest_recommendations(db: Session, organization_id: str, run_id: int) -> list[dict]:
    run = get_workflow(db, organization_id, run_id)
    if run is None:
        raise LookupError("Workflow run not found")
    _require_recommendation_step(run)
    results = workflow_results(run)
    drafts = _audit_drafts(run, results.get("audit"))
    observations = results.get("observation_history")
    history = observations.get("ai_visibility") if isinstance(observations, dict) else None
    if isinstance(history, list) and history:
        drafts.extend(visibility_drafts(run.id, run.site_id, history[-1], len(history) - 1))
    return drafts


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
    _require_recommendation_step(run)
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
