from __future__ import annotations

from mcp.server.fastmcp import FastMCP

from geo_agent.core.config import settings
from geo_agent.core.database import Base, SessionLocal, engine
from geo_agent.core.config_service import get_config, save_config, validate_config
from geo_agent.core.schemas import SiteConfig
from geo_agent.core.skills import get_skill, list_skills
from geo_agent.core.workflow_service import get_workflow, start_workflow, submit_step

Base.metadata.create_all(bind=engine)
mcp = FastMCP("geo-agent-mcp")


@mcp.tool()
def geo_access() -> dict:
    """Return the organization context for this locally authorized MCP connection."""
    if not settings()["api_token"]:
        raise PermissionError("GEO_AGENT_API_TOKEN is not configured for this MCP server")
    return {"authorized": True, "organization_id": settings()["organization_id"],
            "capabilities": ["geo_learning", "site_config", "config_validation"]}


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


def main() -> None:
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()


@mcp.tool()
def geo_start_workflow(site_id: str = "default") -> dict:
    """Start a persisted standard GEO workflow for the configured organization."""
    with SessionLocal() as db:
        run = start_workflow(db, settings()["organization_id"], site_id)
        return {"id": run.id, "status": run.status, "current_step": run.current_step}


@mcp.tool()
def geo_get_workflow(run_id: int) -> dict:
    """Get the current status and submitted step results for a GEO workflow."""
    import json
    with SessionLocal() as db:
        run = get_workflow(db, settings()["organization_id"], run_id)
        if run is None:
            raise ValueError("Workflow run not found")
        return {"id": run.id, "status": run.status, "current_step": run.current_step,
                "results": json.loads(run.results_json)}


@mcp.tool()
def geo_submit_workflow_step(run_id: int, step_id: str, result: dict) -> dict:
    """Submit the current workflow step result; steps must be completed in order."""
    with SessionLocal() as db:
        run = submit_step(db, settings()["organization_id"], run_id, step_id, result)
        return {"id": run.id, "status": run.status, "current_step": run.current_step}


