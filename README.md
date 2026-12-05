# GEO Agent MCP

A lightweight, standalone backend that lets authorized AI agents learn GEO standards, load organization-specific configuration, and execute a reviewed GEO workflow.

## Implemented

**V0.1 — Agent access and GEO learning**
- Bearer-token protected REST API.
- MCP tools for agent access, skill discovery, and organization configuration.
- Versioned GEO skills stored as Markdown.
- Validated organization/site configuration.
- SQLite for local development; PostgreSQL for deployment.

**V0.2 — Initial workflow execution**
- Persisted standard GEO workflow runs.
- Ordered steps: learn, configure, audit, content, review, recommend.
- REST and MCP tools to start, inspect and submit workflow steps.
- Step results stored with timestamps and organization-scoped lookup.

Workflow step submissions are agent-driven. The audit, review, anomaly and recommendation stages are not yet automated or independently enforced; those are later milestones.

## Quick start

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
export GEO_AGENT_API_TOKEN="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
uvicorn geo_agent.api.app:app --reload
```

Set `GEO_AGENT_API_TOKEN` before exposing the REST API. SQLite is the local default. Set `DATABASE_URL` to a PostgreSQL DSN for deployment.

## MCP

Run the stdio MCP server:

```bash
geo-agent-mcp
```

The MCP process is intended to be launched by a trusted local agent host. The REST API uses bearer-token authentication. Do not pass secrets as MCP tool arguments or put credentials in prompts/source control.

## API

- `GET /health`
- `GET /api/v1/access`
- `GET /api/v1/skills`
- `GET /api/v1/skills/{skill_id}`
- `GET /api/v1/config`
- `PUT /api/v1/config`
- `POST /api/v1/config/validate`
- `POST /api/v1/workflows`
- `GET /api/v1/workflows/{run_id}`
- `POST /api/v1/workflows/{run_id}/steps/{step_id}`

All `/api/v1` endpoints require `Authorization: Bearer <GEO_AGENT_API_TOKEN>`.

## Security and scope

- Use a long random API token and HTTPS in any shared environment.
- V0.1 uses a single configured organization context and token per deployment, not a multi-tenant hosted service.
- MCP stdio should only be exposed to a trusted local process.
- Configuration writes are validated and versioned. They do not publish or modify a live website.
- Skills are read-only inputs; agent-generated content is not automatically promoted into shared skills.
- Workflow steps are persisted, but step execution is agent-driven rather than automatically orchestrated.

## Development

```bash
pytest
ruff check .
```

See [docs/architecture.md](docs/architecture.md) and [docs/roadmap.md](docs/roadmap.md).
