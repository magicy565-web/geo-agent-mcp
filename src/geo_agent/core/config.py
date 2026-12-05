from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path


def resource_dir(env_name: str, directory_name: str) -> Path:
    configured = os.getenv(env_name)
    if configured:
        return Path(configured).expanduser().resolve()
    working_directory = Path.cwd() / directory_name
    if working_directory.is_dir():
        return working_directory
    package_root = Path(__file__).resolve().parents[1]
    bundled = package_root / directory_name
    if bundled.is_dir():
        return bundled
    # Editable installs keep the assets at the root of the checkout.
    return package_root.parent.parent / directory_name


@lru_cache
def settings() -> dict[str, str]:
    return {
        "api_token": os.getenv("GEO_AGENT_API_TOKEN", ""),
        "review_token": os.getenv("GEO_REVIEW_TOKEN", ""),
        "database_url": os.getenv("DATABASE_URL", "sqlite:///./geo_agent.db"),
        "organization_id": os.getenv("GEO_ORGANIZATION_ID", "default"),
        "limelit_mcp_url": os.getenv("LIMELIT_MCP_URL", "").rstrip("/"),
        "limelit_mcp_token": os.getenv("LIMELIT_MCP_TOKEN", ""),
    }
