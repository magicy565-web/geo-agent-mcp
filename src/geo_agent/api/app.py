from __future__ import annotations

from fastapi import Depends, FastAPI, HTTPException
from sqlalchemy import text
from sqlalchemy.orm import Session

from geo_agent.api.auth import require_agent
from geo_agent.core.config import settings
from geo_agent.core.database import Base, SessionLocal, engine
from geo_agent.core.config_service import get_config, save_config, validate_config
from geo_agent.core.schemas import ConfigEnvelope, SiteConfig
from geo_agent.core.skills import get_skill, list_skills
from geo_agent.core.workflow_service import get_workflow, start_workflow, submit_step

Base.metadata.create_all(bind=engine)
app = FastAPI(title="GEO Agent MCP", version="0.1.0")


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
    return {"authorized": True, "organization_id": cfg["organization_id"],
            "capabilities": ["geo_learning", "site_config", "config_validation"]}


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
    import json
    return {"id": run.id, "status": run.status, "current_step": run.current_step,
            "results": json.loads(run.results_json)}


@app.post("/api/v1/workflows/{run_id}/steps/{step_id}", dependencies=[Depends(require_agent)])
def workflow_submit_step(run_id: int, step_id: str, body: dict,
                         db: Session = Depends(db_session)):
    try:
        run = submit_step(db, settings()["organization_id"], run_id, step_id, body)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return {"id": run.id, "status": run.status, "current_step": run.current_step}
