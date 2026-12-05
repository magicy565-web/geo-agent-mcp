# GEO Agent MCP

A lightweight, standalone backend that lets authorized AI agents learn GEO standards, load organization-specific configuration, and follow a reviewed GEO workflow.

## Implemented capabilities

- **Agent access and learning:** bearer-token REST API, MCP stdio tools, versioned GEO Skills and organization/site configuration.
- **Workflow:** persisted standard GEO runs with ordered steps and timestamped submissions.
- **Independent review:** a separate reviewer token protects review decisions. The execution agent cannot submit its own review through the workflow API.
- **Feedback:** review history is returned to the agent; NEEDS_REVISION and BLOCKED runs can be resubmitted at the current step.
- **Anomaly review:** agents can report anomalies with evidence; reviewers can confirm, dismiss or resolve them.
- **Recommendations:** agents can create recommendations with evidence and acceptance criteria; reviewers can approve or reject them.
- **Minimal console:** a small operator page at `/` for viewing workflows, feedback, anomalies and recommendations.

## Workflow

`learn → configure → audit → content → independent review → recommend`

The agent executes GEO work and submits results. A separate reviewer identity must approve the content stage before the workflow can proceed to recommendations.

## Quick start

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
export GEO_AGENT_API_TOKEN="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
export GEO_REVIEW_TOKEN="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
uvicorn geo_agent.api.app:app --reload
```

Use different random values for agent and reviewer tokens. The default local database is SQLite. Set `DATABASE_URL` to a PostgreSQL DSN for deployment.

Open `http://127.0.0.1:8000/` for the minimal console.

## MCP

Run the stdio MCP server:

```bash
geo-agent-mcp
```

The MCP process is intended to be launched by a trusted local agent host. The REST API uses the agent bearer token. Independent review is intentionally exposed through the separately authenticated REST reviewer endpoint, not the execution-agent MCP tools.

## REST API

Agent token required:
- `GET /api/v1/access`
- `GET /api/v1/skills` and `GET /api/v1/skills/{skill_id}`
- `GET /api/v1/config`, `PUT /api/v1/config`, `POST /api/v1/config/validate`
- `POST /api/v1/workflows`
- `GET /api/v1/workflows/{run_id}`
- `POST /api/v1/workflows/{run_id}/steps/{step_id}`
- `GET /api/v1/workflows/{run_id}/feedback`
- `POST /api/v1/anomalies`, `GET /api/v1/anomalies`
- `POST /api/v1/recommendations`, `GET /api/v1/recommendations`

Reviewer token required:
- `POST /api/v1/workflows/{run_id}/review`
- `POST /api/v1/anomalies/{anomaly_id}/review`
- `POST /api/v1/recommendations/{recommendation_id}/decision`

All protected endpoints use `Authorization: Bearer <token>`, with `GEO_AGENT_API_TOKEN` for agents and `GEO_REVIEW_TOKEN` for reviewers.

## Scope and limitations

- One configured organization context per deployment in this version; this is not yet a hosted multi-tenant SaaS.
- MCP stdio should only be exposed to a trusted local process.
- Workflow submissions are agent-driven; there is no autonomous scheduler or LLM runtime in this backend.
- Review decisions are separated by credential, but reviewer identities and fine-grained roles are not yet managed individually.
- Recommendations require evidence references but the backend does not independently verify the truth of external evidence.
- No website publishing is performed.
- GEO improvements cannot guarantee ChatGPT inclusion, ranking or citations.

## Development

```bash
pytest
ruff check .
```

See [docs/architecture.md](docs/architecture.md) and [docs/roadmap.md](docs/roadmap.md).
