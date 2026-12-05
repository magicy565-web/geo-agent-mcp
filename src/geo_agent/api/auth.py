from __future__ import annotations

import secrets

from fastapi import Header, HTTPException

from geo_agent.core.config import settings


def require_agent(authorization: str | None = Header(default=None)) -> None:
    expected = settings()["api_token"]
    if not expected:
        raise HTTPException(status_code=503, detail="GEO_AGENT_API_TOKEN is not configured")
    supplied = authorization or ""
    if not supplied.startswith("Bearer ") or not secrets.compare_digest(
        supplied[7:], expected
    ):
        raise HTTPException(status_code=401, detail="Invalid or missing bearer token")
