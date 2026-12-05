from __future__ import annotations

from mcp.server.fastmcp import FastMCP

from geo_agent.core.config import settings
from geo_agent.core.database import Base, SessionLocal, engine
from geo_agent.core.config_service import get_config, save_config, validate_config
from geo_agent.core.schemas import SiteConfig
from geo_agent.core.skills import get_skill, list_skills

Base.metadata.create_all(bind=engine)
mcp = FastMCP("geo-agent-mcp")


def _authorize(token: str) -> None:
    expected = settings()["api_token"]
    if not expected or token != expected:
        raise PermissionError("Agent access denied: provide the configured GEO_AGENT_API_TOKEN")


@mcp.tool()
def geo_access(token: str) -> dict:
    """Authenticate an agent and return its authorized organization context."""
    _authorize(token)
    return {"authorized": True, "organization_id": settings()["organization_id"],
            "capabilities": ["geo_learning", "site_config", "config_validation"]}


@mcp.tool()
def geo_learn(token: str, skill_id: str = "") -> dict:
    """List GEO learning skills, or retrieve one skill by its ID."""
    _authorize(token)
    if not skill_id:
        return {"skills": list_skills()}
    content = get_skill(skill_id)
    if content is None:
        raise ValueError("Unknown skill")
    return {"id": skill_id, "content": content}


@mcp.tool()
def geo_get_config(token: str, site_id: str = "default") -> dict:
    """Read the current GEO configuration for the authorized organization."""
    _authorize(token)
    with SessionLocal() as db:
        config, version = get_config(db, settings()["organization_id"], site_id)
        return {"config": config.model_dump() if config else None, "version": version}


@mcp.tool()
def geo_save_config(token: str, config: dict) -> dict:
    """Validate and save GEO configuration. This never publishes website changes."""
    _authorize(token)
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
