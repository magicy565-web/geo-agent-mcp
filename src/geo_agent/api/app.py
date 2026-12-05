from __future__ import annotations

from collections.abc import Callable

from fastapi import Depends, FastAPI, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy import text
from sqlalchemy.orm import Session

from geo_agent.api.auth import require_agent, require_reviewer
from geo_agent.core.anomaly_service import (
    anomaly_dict,
    list_anomalies,
    report_anomaly,
    review_anomaly,
)
from geo_agent.core.audit_service import run_configured_site_audit
from geo_agent.core.config import resource_dir, settings
from geo_agent.core.config_service import get_config, save_config, validate_config
from geo_agent.core.database import Base, SessionLocal, engine
from geo_agent.core.models import WorkflowRun
from geo_agent.core.recommendation_service import (
    create_recommendation,
    decide_recommendation,
    list_recommendations,
    recommendation_dict,
    suggest_recommendations,
)
from geo_agent.core.review_service import get_feedback, review_workflow
from geo_agent.core.schemas import (
    AnomalyReview,
    AnomalySubmission,
    ConfigEnvelope,
    RecommendationDecision,
    RecommendationSubmission,
    ReviewSubmission,
    SiteAuditRequest,
    VisibilitySnapshotRequest,
)
from geo_agent.core.skills import get_skill, list_skills
from geo_agent.core.visibility_service import measure_visibility_for_workflow
from geo_agent.core.workflow_service import (
    cancel_workflow,
    get_workflow,
    retry_workflow,
    start_workflow,
    submit_step,
    workflow_results,
)

Base.metadata.create_all(bind=engine)
app = FastAPI(title="GEO Agent MCP", version="0.5.0")


WEB_INDEX = resource_dir("GEO_WEB_DIR", "web") / "index.html"


@app.get("/", include_in_schema=False)
def console():
    if not WEB_INDEX.is_file():
        raise HTTPException(status_code=404, detail="Web console is not packaged")
    return FileResponse(WEB_INDEX)


def db_session():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@app.get("/health")
def health():
    with engine.connect() as conn:
        conn.execute(text("SELECT 1"))
    return {"status": "ok", "version": app.version}


@app.get("/api/v1/access", dependencies=[Depends(require_agent)])
def access():
    cfg = settings()
    return {
        "authorized": True,
        "organization_id": cfg["organization_id"],
        "capabilities": [
            "geo_learning", "site_config", "config_validation", "workflow",
            "site_audit", "visibility_measurement", "feedback",
            "anomaly_reporting", "recommendations",
        ],
    }


@app.get("/api/v1/skills", dependencies=[Depends(require_agent)])
def skills():
    return {"skills": list_skills()}


@app.get("/api/v1/skills/{skill_id}", dependencies=[Depends(require_agent)])
def skill(skill_id: str):
    content = get_skill(skill_id)
    if content is None:
        raise HTTPException(status_code=404, detail="Skill not found")
    return {"id": skill_id, "content": content}


@app.get("/api/v1/config", dependencies=[Depends(require_agent)])
def read_config(site_id: str = "default", db: Session = Depends(db_session)):
    cfg, version = get_config(db, settings()["organization_id"], site_id)
    return {"config": cfg, "version": version}


@app.put("/api/v1/config", dependencies=[Depends(require_agent)])
def write_config(body: ConfigEnvelope, db: Session = Depends(db_session)):
    result = validate_config(body.config)
    if not result.valid:
        raise HTTPException(status_code=422, detail=result.model_dump())
    version = save_config(db, settings()["organization_id"], body.config)
    return {"saved": True, "version": version, "validation": result.model_dump()}


@app.post("/api/v1/config/validate", dependencies=[Depends(require_agent)])
def check_config(body: ConfigEnvelope):
    return validate_config(body.config).model_dump()


@app.post("/api/v1/workflows", dependencies=[Depends(require_agent)])
def create_workflow(site_id: str = "default", db: Session = Depends(db_session)):
    run = start_workflow(db, settings()["organization_id"], site_id)
    return {"id": run.id, "status": run.status, "current_step": run.current_step}


@app.get("/api/v1/workflows/{run_id}", dependencies=[Depends(require_agent)])
def workflow_status(run_id: int, db: Session = Depends(db_session)):
    run = get_workflow(db, settings()["organization_id"], run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Workflow run not found")
    return {
        "id": run.id,
        "status": run.status,
        "current_step": run.current_step,
        "results": workflow_results(run),
        "feedback": get_feedback(db, settings()["organization_id"], run_id),
    }


def _apply_workflow_control(
    control: Callable[[Session, str, int], WorkflowRun], db: Session, run_id: int
):
    try:
        run = control(db, settings()["organization_id"], run_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return {"id": run.id, "status": run.status, "current_step": run.current_step}


@app.post("/api/v1/workflows/{run_id}/cancel", dependencies=[Depends(require_agent)])
def workflow_cancel(run_id: int, db: Session = Depends(db_session)):
    """Cancel this workflow and retain its current step and submissions."""
    return _apply_workflow_control(cancel_workflow, db, run_id)


@app.post("/api/v1/workflows/{run_id}/retry", dependencies=[Depends(require_agent)])
def workflow_retry(run_id: int, db: Session = Depends(db_session)):
    """Resume a cancelled workflow at its previous status and step."""
    return _apply_workflow_control(retry_workflow, db, run_id)


@app.post("/api/v1/workflows/{run_id}/steps/{step_id}",
          dependencies=[Depends(require_agent)])
def workflow_submit_step(
    run_id: int, step_id: str, body: dict, db: Session = Depends(db_session)
):
    try:
        run = submit_step(db, settings()["organization_id"], run_id, step_id, body)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return {"id": run.id, "status": run.status, "current_step": run.current_step}


@app.post("/api/v1/workflows/{run_id}/review",
          dependencies=[Depends(require_reviewer)])
def workflow_review(
    run_id: int, body: ReviewSubmission, db: Session = Depends(db_session)
):
    try:
        record, status = review_workflow(
            db, settings()["organization_id"], run_id, body.decision,
            body.feedback, body.evidence, body.reviewer_label,
        )
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return {"review_id": record.id, "decision": record.decision, "workflow_status": status}


@app.get("/api/v1/workflows/{run_id}/feedback",
         dependencies=[Depends(require_agent)])
def workflow_feedback(run_id: int, db: Session = Depends(db_session)):
    if get_workflow(db, settings()["organization_id"], run_id) is None:
        raise HTTPException(status_code=404, detail="Workflow run not found")
    return {"feedback": get_feedback(db, settings()["organization_id"], run_id)}


@app.post("/api/v1/anomalies", dependencies=[Depends(require_agent)])
def create_anomaly(body: AnomalySubmission, db: Session = Depends(db_session)):
    try:
        row = report_anomaly(db, settings()["organization_id"], body.model_dump())
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return anomaly_dict(row)


@app.get("/api/v1/anomalies", dependencies=[Depends(require_agent)])
def anomalies(status: str | None = None, db: Session = Depends(db_session)):
    return {"anomalies": [
        anomaly_dict(row) for row in
        list_anomalies(db, settings()["organization_id"], status)
    ]}


@app.post("/api/v1/anomalies/{anomaly_id}/review",
          dependencies=[Depends(require_reviewer)])
def anomaly_review(
    anomaly_id: int, body: AnomalyReview, db: Session = Depends(db_session)
):
    try:
        row = review_anomaly(
            db, settings()["organization_id"], anomaly_id, body.decision, body.note
        )
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return anomaly_dict(row)


@app.get("/api/v1/workflows/{run_id}/recommendation-suggestions",
         dependencies=[Depends(require_agent)])
def workflow_recommendation_suggestions(run_id: int, db: Session = Depends(db_session)):
    """Preview evidence-linked recommendations for a workflow after independent review."""
    try:
        suggestions = suggest_recommendations(db, settings()["organization_id"], run_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return {"suggestions": suggestions}


@app.post("/api/v1/recommendations", dependencies=[Depends(require_agent)])
def recommendation_create(
    body: RecommendationSubmission, db: Session = Depends(db_session)
):
    try:
        row = create_recommendation(
            db, settings()["organization_id"], body.model_dump()
        )
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return recommendation_dict(row)


@app.get("/api/v1/recommendations", dependencies=[Depends(require_agent)])
def recommendations(status: str | None = None, db: Session = Depends(db_session)):
    return {"recommendations": [
        recommendation_dict(row) for row in
        list_recommendations(db, settings()["organization_id"], status)
    ]}


@app.post("/api/v1/recommendations/{recommendation_id}/decision",
          dependencies=[Depends(require_reviewer)])
def recommendation_decision(
    recommendation_id: int, body: RecommendationDecision,
    db: Session = Depends(db_session),
):
    try:
        row = decide_recommendation(
            db, settings()["organization_id"], recommendation_id,
            body.decision, body.note,
        )
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return recommendation_dict(row)


@app.post("/api/v1/site-audits", dependencies=[Depends(require_agent)])
def site_audit(body: SiteAuditRequest, db: Session = Depends(db_session)):
    try:
        return run_configured_site_audit(
            db, settings()["organization_id"], body.site_id, body.workflow_run_id
        )
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"GEO audit failed: {type(exc).__name__}") from exc


@app.post("/api/v1/visibility-snapshots", dependencies=[Depends(require_agent)])
async def visibility_snapshot(
    body: VisibilitySnapshotRequest, db: Session = Depends(db_session)
):
    try:
        return await measure_visibility_for_workflow(
            db, settings()["organization_id"], body.site_id,
            body.workflow_run_id, body.days,
        )
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
