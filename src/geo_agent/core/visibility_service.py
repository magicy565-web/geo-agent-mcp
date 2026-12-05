from __future__ import annotations

from typing import Any

from geo_agent.core.config import settings


def _tool_data(result: Any, tool_name: str) -> Any:
    if getattr(result, "is_error", False):
        messages = [
            getattr(item, "text", "")
            for item in getattr(result, "content", [])
            if getattr(item, "text", "")
        ]
        raise RuntimeError(f"Limelit tool '{tool_name}' failed: {' '.join(messages)[:1000]}")
    structured = getattr(result, "structured_content", None)
    if structured is not None:
        return structured
    messages = [
        getattr(item, "text", "")
        for item in getattr(result, "content", [])
        if getattr(item, "text", "")
    ]
    return {"text": "\n".join(messages)}


async def fetch_visibility_snapshot(days: int = 30) -> dict:
    cfg = settings()
    endpoint = cfg["limelit_mcp_url"]
    token = cfg["limelit_mcp_token"]
    if not endpoint or not token:
        raise RuntimeError("Configure LIMELIT_MCP_URL and LIMELIT_MCP_TOKEN to enable AI visibility measurement")
    if days < 1 or days > 365:
        raise ValueError("days must be between 1 and 365")

    try:
        import httpx2
        from mcp import ClientSession
        from mcp.client.streamable_http import streamable_http_client
    except ImportError as exc:
        raise RuntimeError("The MCP HTTP client dependency is unavailable") from exc

    headers = {"Authorization": f"Bearer {token}"}
    async with httpx2.AsyncClient(headers=headers, timeout=60.0) as http_client:
        async with streamable_http_client(endpoint, http_client=http_client) as (read_stream, write_stream):
            async with ClientSession(read_stream, write_stream) as session:
                await session.initialize()
                active = _tool_data(await session.call_tool("get_active_property", {}), "get_active_property")
                setup = active.get("setup", {}) if isinstance(active, dict) else {}
                targets = _tool_data(await session.call_tool("list_targets", {}), "list_targets")

                snapshot = {
                    "provider": "limelit-open",
                    "window_days": days,
                    "active_property": active,
                    "targets": targets,
                    "measurement_note": (
                        "Limelit target access modes are preserved as returned. "
                        "API and scraped consumer-surface observations must not be averaged together."
                    ),
                }
                if isinstance(setup, dict) and setup.get("has_answers") is False:
                    snapshot["data_state"] = setup.get("data_state", "no_answers")
                    snapshot["setup"] = setup
                    return snapshot

                calls = {
                    "overview": ("get_overview_kpis", {"days": days}),
                    "history": ("get_kpi_history", {"days": days}),
                    "top_sources": ("list_top_sources", {"days": days, "limit": 25}),
                    "competitors": ("list_competitors", {}),
                }
                for key, (tool_name, arguments) in calls.items():
                    result = await session.call_tool(tool_name, arguments)
                    snapshot[key] = _tool_data(result, tool_name)

                snapshot["data_state"] = setup.get("data_state", "measured") if isinstance(setup, dict) else "measured"
                return snapshot


async def measure_visibility_for_workflow(
    db, organization_id: str, site_id: str, workflow_run_id: int, days: int = 30
) -> dict:
    from urllib.parse import urlparse

    from geo_agent.core.config_service import get_config
    from geo_agent.core.workflow_service import get_workflow, record_observation

    config, _version = get_config(db, organization_id, site_id)
    if config is None:
        raise LookupError("GEO configuration is missing for this site")
    run = get_workflow(db, organization_id, workflow_run_id)
    if run is None or run.site_id != site_id:
        raise LookupError("Workflow run was not found for this organization and site")
    if run.status != "running" or run.current_step not in {"content", "review", "recommend"}:
        raise ValueError("Visibility measurement is only available after the audit step")

    snapshot = await fetch_visibility_snapshot(days)
    active = snapshot.get("active_property") or {}
    # Limelit Open's get_active_property contract names this field website_domain.
    limelit_domain = (
        active.get("website_domain") or active.get("domain") or active.get("website")
    )
    setup = active.get("setup") or {}
    expected_host = urlparse(str(config.site_url)).hostname or ""
    if limelit_domain:
        candidate = str(limelit_domain)
        parsed = urlparse(candidate if "://" in candidate else f"//{candidate}")
        actual_host = (parsed.hostname or "").lower().removeprefix("www.")
        if actual_host and actual_host != expected_host.lower().removeprefix("www."):
            raise ValueError(
                f"Limelit property domain '{actual_host}' does not match configured site domain "
                f"'{expected_host}'. Refusing to attach measurements to the wrong site."
            )
    elif setup.get("has_answers") is True:
        raise ValueError("Limelit returned answer data without an identifiable property domain")

    record_observation(
        db, organization_id, workflow_run_id, site_id, "ai_visibility", snapshot
    )
    return snapshot
