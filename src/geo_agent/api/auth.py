from __future__ import annotations

import secrets

from fastapi import Header, HTTPException

from geo_agent.core.config import settings


def _check_token(expected: str, authorization: str | None, missing_message: str) -> None:
    if not expected:
        raise HTTPException(status_code=503, detail=missing_message)
    supplied = authorization or ""
    if not supplied.startswith("Bearer ") or not secrets.compare_digest(
        supplied[7:], expected
    ):
        raise HTTPException(status_code=401, detail="Invalid or missing bearer token")


def require_agent(authorization: str | None = Header(default=None)) -> None:
    _check_token(
        settings()["api_token"], authorization,
        "GEO_AGENT_API_TOKEN is not configured",
    )


def require_reviewer(authorization: str | None = Header(default=None)) -> None:
    cfg = settings()
    if not cfg["review_token"] or secrets.compare_digest(
        cfg["review_token"], cfg["api_token"]
    ):
        raise HTTPException(
            status_code=503,
            detail="GEO_REVIEW_TOKEN must be configured and differ from GEO_AGENT_API_TOKEN",
        )
    _check_token(cfg["review_token"], authorization, "GEO_REVIEW_TOKEN is not configured")
