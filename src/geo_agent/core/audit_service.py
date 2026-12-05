from __future__ import annotations

import json
from dataclasses import asdict, is_dataclass
from importlib.metadata import PackageNotFoundError, version

from sqlalchemy.orm import Session

from geo_agent.core.config_service import get_config
from geo_agent.core.workflow_service import get_workflow, submit_step


def run_configured_site_audit(
    db: Session, organization_id: str, site_id: str, workflow_run_id: int
) -> dict:
    config, _config_version = get_config(db, organization_id, site_id)
    if config is None:
        raise LookupError("GEO configuration is missing for this site")
    if "audit" not in config.allowed_actions:
        raise PermissionError("The site's GEO configuration does not allow technical audits")

    run = get_workflow(db, organization_id, workflow_run_id)
    if run is None or run.site_id != site_id:
        raise LookupError("Workflow run was not found for this organization and site")
    if run.status != "running" or run.current_step != "audit":
        raise ValueError("The workflow must be waiting at the audit step")
    expected_updated_at = run.updated_at

    try:
        from geo_optimizer.core.audit import run_full_audit
    except ImportError as exc:
        raise RuntimeError(
            "GEO Optimizer adapter is not installed. Install geo-agent-mcp[geo-audit]."
        ) from exc

    result = run_full_audit(
        str(config.site_url),
        use_cache=False,
        load_plugins=False,
        check_links=False,
    )
    audit_error = getattr(result, "error", None)
    if audit_error:
        # Do not advance the workflow when the upstream audit could not produce findings.
        raise RuntimeError(f"GEO Optimizer could not complete the site audit: {audit_error}")

    details = asdict(result) if is_dataclass(result) else {}
    try:
        provider_version = version("geo-optimizer-skill")
    except PackageNotFoundError:
        provider_version = "unknown"

    payload = {
        "provider": "geo-optimizer-skill",
        "provider_version": provider_version,
        "url": getattr(result, "url", str(config.site_url)),
        "timestamp": getattr(result, "timestamp", ""),
        "score": getattr(result, "score", None),
        "band": getattr(result, "band", "unknown"),
        "http_status": getattr(result, "http_status", 0),
        "error": getattr(result, "error", None),
        "score_breakdown": getattr(result, "score_breakdown", {}),
        "recommendations": getattr(result, "recommendations", []),
        "robots": details.get("robots", {}),
        "llms": details.get("llms", {}),
        "schema": details.get("schema", {}),
        "meta": details.get("meta", {}),
        "content": details.get("content", {}),
        "access_gate": details.get("access_gate", {}),
        "citability": details.get("citability", {}),
        "score_version": details.get("score_version"),
        "score_max": details.get("score_max", {}),
        "audit_duration_ms": details.get("audit_duration_ms"),
        "signals": details.get("signals", {}),
        "ai_discovery": details.get("ai_discovery", {}),
        "cdn_check": details.get("cdn_check", {}),
        "bot_blocks": details.get("bot_blocks", []),
        "brand_entity": details.get("brand_entity", {}),
        "webmcp": details.get("webmcp", {}),
        "trust_stack": details.get("trust_stack", {}),
        "rag_chunk": details.get("rag_chunk", {}),
        "platform_citation": details.get("platform_citation", {}),
        "negative_signals": details.get("negative_signals", {}),
        "prompt_injection": details.get("prompt_injection", {}),
        "google_ai": details.get("google_ai", {}),
        "extra_checks": details.get("extra_checks", {}),
    }
    payload = json.loads(json.dumps(payload, ensure_ascii=False, default=str))
    submit_step(
        db, organization_id, workflow_run_id, "audit", payload,
        trusted_audit_result=True, expected_updated_at=expected_updated_at,
    )
    return payload
