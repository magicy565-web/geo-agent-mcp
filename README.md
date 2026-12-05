# GEO Agent MCP

A lightweight, standalone backend that lets authorized AI agents learn GEO standards, load organization-specific configuration, and execute a reviewed GEO workflow.

## Current scope

**V0.1 — Agent access and GEO learning**

- Bearer-token protected REST API.
- MCP tools for agent access, skill discovery, and organization configuration.
- Versioned GEO skills stored as Markdown.
- Validated organization/site configuration.
- SQLite for local development; PostgreSQL for deployment.
- Minimal health endpoint and tests.

Workflow execution, independent review, feedback, anomaly review, and recommendations are planned for later versions. They are not represented as implemented in V0.1.

## Quick start

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env
uvicorn geo_agent.api.app:app --reload
```

Set `GEO_AGENT_API_TOKEN` before exposing the REST API. The default local database is SQLite. Set `DATABASE_URL` to a PostgreSQL DSN for deployment.

## MCP

Run the stdio MCP server:

```bash
geo-agent-mcp
```

The MCP process reads `GEO_AGENT_API_TOKEN` and `DATABASE_URL` from its environment. Do not put credentials in prompts or source control.

## API

- `GET /health`
- `GET /api/v1/access`
- `GET /api/v1/skills`
- `GET /api/v1/skills/{skill_id}`
- `GET /api/v1/config`
- `PUT /api/v1/config`
- `POST /api/v1/config/validate`

All `/api/v1` endpoints require `Authorization: Bearer <GEO_AGENT_API_TOKEN>`.

## Security notes

- Use a long random API token and HTTPS in any shared environment.
- The first version uses a single configured agent token and a single organization context. Per-agent identities and multi-tenant token management are future work.
- Configuration writes are validated and versioned. They do not publish or modify a live website.
- Skills are read-only inputs; agent-generated content is not automatically promoted into shared skills.

## Development

```bash
pytest
ruff check .
```

See [docs/architecture.md](docs/architecture.md) and [docs/roadmap.md](docs/roadmap.md).
