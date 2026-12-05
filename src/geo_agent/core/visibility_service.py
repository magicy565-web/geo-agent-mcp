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
