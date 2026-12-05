from __future__ import annotations

import os
from functools import lru_cache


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
