from __future__ import annotations

from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations

from geo_agent.core.anomaly_service import anomaly_dict, list_anomalies, report_anomaly
from geo_agent.core.audit_service import run_configured_site_audit
from geo_agent.core.config import settings
from geo_agent.core.config_service import get_config, save_config, validate_config
from geo_agent.core.database import Base, SessionLocal, engine
from geo_agent.core.recommendation_service import (
    create_recommendation,
    list_recommendations,
    recommendation_dict,
    suggest_recommendations,
)
from geo_agent.core.review_service import get_feedback
from geo_agent.core.schemas import AnomalySubmission, RecommendationSubmission, SiteConfig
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
mcp = FastMCP("geo-agent-mcp")


@mcp.tool()
def geo_access() -> dict:
    """Return the organization context for this trusted local MCP connection."""
    if not settings()["api_token"]:
        raise PermissionError("GEO_AGENT_API_TOKEN is not configured for this MCP server")
    return {
        "authorized": True,
        "organization_id": settings()["organization_id"],
        "capabilities": [
            "geo_learning", "site_config", "workflow", "site_audit",
            "visibility_measurement", "feedback", "anomaly_reporting", "recommendations",
        ],
    }


@mcp.tool()
def geo_learn(skill_id: str = "") -> dict:
    """List GEO learning skills, or retrieve one skill by its ID."""
    if not skill_id:
        return {"skills": list_skills()}
    content = get_skill(skill_id)
    if content is None:
        raise ValueError("Unknown skill")
    return {"id": skill_id, "content": content}


@mcp.tool()
def geo_get_config(site_id: str = "default") -> dict:
    """Read the current GEO configuration for this MCP server's organization."""
    with SessionLocal() as db:
        config, version = get_config(db, settings()["organization_id"], site_id)
        return {"config": config.model_dump() if config else None, "version": version}


@mcp.tool()
def geo_save_config(config: dict) -> dict:
    """Validate and save GEO configuration. This never publishes website changes."""
    parsed = SiteConfig.model_validate(config)
    validation = validate_config(parsed)
    if not validation.valid:
        return {"saved": False, "validation": validation.model_dump()}
    with SessionLocal() as db:
        version = save_config(db, settings()["organization_id"], parsed)
    return {"saved": True, "version": version, "validation": validation.model_dump()}


@mcp.tool()
def geo_start_workflow(site_id: str = "default") -> dict:
    """Start a persisted standard GEO workflow for the configured organization."""
    with SessionLocal() as db:
        run = start_workflow(db, settings()["organization_id"], site_id)
        return {"id": run.id, "status": run.status, "current_step": run.current_step}


@mcp.tool()
def geo_get_workflow(run_id: int) -> dict:
    """Get workflow status, submitted results and review feedback."""
    with SessionLocal() as db:
        run = get_workflow(db, settings()["organization_id"], run_id)
        if run is None:
            raise ValueError("Workflow run not found")
        return {
            "id": run.id,
            "status": run.status,
            "current_step": run.current_step,
            "results": workflow_results(run),
            "feedback": get_feedback(db, settings()["organization_id"], run_id),
        }


@mcp.tool()
def geo_submit_workflow_step(run_id: int, step_id: str, result: dict) -> dict:
    """Submit the current workflow step; the review step is reserved for reviewers."""
    with SessionLocal() as db:
        run = submit_step(db, settings()["organization_id"], run_id, step_id, result)
        return {"id": run.id, "status": run.status, "current_step": run.current_step}


@mcp.tool()
def geo_cancel_workflow(run_id: int) -> dict:
    """Cancel a workflow and retain its current step and submissions."""
    with SessionLocal() as db:
        run = cancel_workflow(db, settings()["organization_id"], run_id)
        return {"id": run.id, "status": run.status, "current_step": run.current_step}


@mcp.tool()
def geo_retry_workflow(run_id: int) -> dict:
    """Resume a cancelled workflow at its previous status and step."""
    with SessionLocal() as db:
        run = retry_workflow(db, settings()["organization_id"], run_id)
        return {"id": run.id, "status": run.status, "current_step": run.current_step}


@mcp.tool()
def geo_get_feedback(run_id: int) -> dict:
    """Retrieve independent reviewer feedback for a workflow run."""
    with SessionLocal() as db:
        if get_workflow(db, settings()["organization_id"], run_id) is None:
            raise ValueError("Workflow run not found")
        return {"feedback": get_feedback(db, settings()["organization_id"], run_id)}


@mcp.tool()
def geo_run_site_audit(site_id: str, workflow_run_id: int) -> dict:
    """Run the installed GEO Optimizer audit for a configured site and submit the workflow audit step."""
    with SessionLocal() as db:
        return run_configured_site_audit(
            db, settings()["organization_id"], site_id, workflow_run_id
        )


@mcp.tool()
async def geo_measure_visibility(site_id: str, workflow_run_id: int, days: int = 30) -> dict:
    """Measure AI search visibility through Limelit and attach it to the matching site workflow."""
    with SessionLocal() as db:
        return await measure_visibility_for_workflow(
            db, settings()["organization_id"], site_id, workflow_run_id, days
        )


@mcp.tool()
def geo_report_anomaly(payload: dict) -> dict:
    """Report an observed GEO or workflow anomaly for independent review."""
    parsed = AnomalySubmission.model_validate(payload)
    with SessionLocal() as db:
        row = report_anomaly(db, settings()["organization_id"], parsed.model_dump())
        return anomaly_dict(row)


@mcp.tool()
def geo_get_anomalies(status: str = "") -> dict:
    """List anomaly reports, optionally filtered by status."""
    with SessionLocal() as db:
        rows = list_anomalies(db, settings()["organization_id"], status or None)
        return {"anomalies": [anomaly_dict(row) for row in rows]}


@mcp.tool(annotations=ToolAnnotations(readOnlyHint=True, openWorldHint=False))
def geo_suggest_recommendations(run_id: int) -> dict[str, list[dict]]:
    """Preview evidence-linked drafts after review. Submit a draft with geo_create_recommendation."""
    with SessionLocal() as db:
        return {"suggestions": suggest_recommendations(db, settings()["organization_id"], run_id)}


@mcp.tool()
def geo_create_recommendation(payload: dict) -> dict:
    """Create an evidence-linked GEO recommendation for independent approval."""
    parsed = RecommendationSubmission.model_validate(payload)
    with SessionLocal() as db:
        row = create_recommendation(db, settings()["organization_id"], parsed.model_dump())
        return recommendation_dict(row)


@mcp.tool()
def geo_get_recommendations(status: str = "") -> dict:
    """List GEO recommendations, optionally filtered by status."""
    with SessionLocal() as db:
        rows = list_recommendations(db, settings()["organization_id"], status or None)
        return {"recommendations": [recommendation_dict(row) for row in rows]}


def main() -> None:
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
