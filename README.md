# GEO skills and optional MCP service

Start with [the GEO audit skill](skills/geo-audit/SKILL.md) to audit a product page from saved text or HTML. Give your agent the skill folder, the page and a buyer question. It returns original passages, evidence-linked edits and acceptance criteria. Give that draft and the same page copy to a separate reviewer.

To try it offline, use the [Pico 2 product-page excerpts](skills/geo-audit/references/product-page.md) and the question at the end of the skill. The example includes a [worked audit](skills/geo-audit/references/audit.json) and an [independent review](skills/geo-audit/references/review.md). Only the files in `skills/geo-audit/` are needed.

The optional Python service described below adds live technical audits, workflow storage and separately authenticated review.

## Implemented capabilities

- **Agent access and learning:** bearer-token REST API, MCP stdio tools, versioned GEO Skills and organization/site configuration.
- **Workflow:** persisted standard GEO runs with ordered steps and timestamped submissions.
- **GEO site audit:** optional adapter to the MIT-licensed GEO Optimizer package. It audits the configured site only when the workflow is at the audit step and the site's allowed actions include `audit`.
- **AI visibility measurement:** optional adapter to Limelit Open over Streamable HTTP MCP. It records active property, targets, KPI overview, history, cited sources and competitors on the workflow.
- **Independent review:** a separate reviewer token protects review decisions. The execution agent cannot submit its own review through the workflow API.
- **Feedback:** review history is returned to the agent; NEEDS_REVISION and BLOCKED runs can be resubmitted at the current step.
- **Anomaly review:** agents can report anomalies with evidence; reviewers can confirm, dismiss or resolve them.
- **Recommendations:** agents can create recommendations with evidence and acceptance criteria; reviewers can approve or reject them.
- **Minimal console:** a small operator page at `/` for viewing workflows, feedback, anomalies and recommendations.

## Workflow

`learn → configure → audit → content → independent review → recommend`

Agents can measure AI visibility after the audit to inform content work. A running workflow can refresh the measurement at the content, review or recommendation step. Each measurement is saved alongside the workflow results.

You can cancel an active run from the console, REST API or MCP (`geo_cancel_workflow`). Retrying it (`geo_retry_workflow`) restores its previous status and step with its submissions and reviewer feedback intact. For example, a run cancelled during independent review returns to the same review gate. Completed and rejected runs are final.

At the recommendation step, call `geo_suggest_recommendations(run_id)` to preview drafts from the saved audit and the latest visibility measurement. Each draft includes an action, acceptance criteria and references to the exact findings in the workflow. Submit a selected draft with `geo_create_recommendation` to send it for independent approval. Repeating the preview leaves the review queue unchanged.

## Start the optional service

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev,geo-audit]"
export GEO_AGENT_API_TOKEN="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
export GEO_REVIEW_TOKEN="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
uvicorn geo_agent.api.app:app --reload
```

Use different random values for agent and reviewer tokens. The default local database is SQLite. Set `DATABASE_URL` to a PostgreSQL DSN for deployment.

Open `http://127.0.0.1:8000/` for the minimal console.

## Optional integrations

### GEO Optimizer
Install with `pip install -e ".[geo-audit]"`. The `geo_run_site_audit` MCP tool runs the technical audit against the configured site and submits the audit workflow step. Direct agent-submitted audit results are disabled.

### Limelit Open
Configure `LIMELIT_MCP_URL` (the remote `/mcp` endpoint) and `LIMELIT_MCP_TOKEN` in the environment. The `geo_measure_visibility` MCP tool calls Limelit's read-only measurement tools and stores the observation in the workflow. It does not trigger a paid evaluation run.

API and scraped consumer-surface targets are kept distinct. A model API response with web search is not presented as the answer shown in the ChatGPT consumer product. Limelit is an optional separate deployment; GEO Agent MCP does not copy its database or source code.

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
- `POST /api/v1/workflows/{run_id}/cancel` and `POST /api/v1/workflows/{run_id}/retry` (no request body)
- `POST /api/v1/workflows/{run_id}/steps/{step_id}`
- `POST /api/v1/site-audits`
- `POST /api/v1/visibility-snapshots`
- `GET /api/v1/workflows/{run_id}/feedback`
- `GET /api/v1/workflows/{run_id}/recommendation-suggestions` returns a `suggestions` array. Each item can be sent directly to `POST /api/v1/recommendations`.
- `POST /api/v1/anomalies`, `GET /api/v1/anomalies`
- `POST /api/v1/recommendations`, `GET /api/v1/recommendations`

Reviewer token required:
- `POST /api/v1/workflows/{run_id}/review`
- `POST /api/v1/anomalies/{anomaly_id}/review`
- `POST /api/v1/recommendations/{recommendation_id}/decision`

All protected endpoints use `Authorization: Bearer <token>`, with `GEO_AGENT_API_TOKEN` for agents and `GEO_REVIEW_TOKEN` for reviewers. The reviewer token must be different from the agent token.

## Scope and limitations

- One configured organization context per deployment in this version; this is not yet a hosted multi-tenant SaaS.
- MCP stdio should only be exposed to a trusted local process.
- Workflow submissions are agent-driven; there is no autonomous scheduler or LLM runtime in this backend.
- Review decisions are separated by credential, but reviewer identities and fine-grained roles are not yet managed individually.
- Recommendations require evidence references but the backend does not independently verify the truth of external evidence.
- GEO scores and AI visibility measurements cannot guarantee ChatGPT inclusion, ranking or citations.
- No website publishing is performed.

## Development

```bash
pytest
ruff check .
```

See [docs/architecture.md](docs/architecture.md), [docs/roadmap.md](docs/roadmap.md) and [docs/THIRD_PARTY_NOTICES.md](docs/THIRD_PARTY_NOTICES.md).
