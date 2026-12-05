# Architecture

## Product boundary

GEO Agent MCP is a small, standalone GEO work backend. It is not a website builder, a general-purpose autonomous agent platform, or a multi-tenant SaaS control plane.

## Runtime

- FastAPI provides the REST API and minimal operator console.
- MCP stdio exposes learning, configuration, workflow, feedback, anomaly and recommendation tools to a trusted local agent host.
- SQLAlchemy persists configuration, workflow runs, reviews, anomalies and recommendations.
- SQLite is the local default; PostgreSQL is supported through DATABASE_URL.
- GEO technical auditing is integrated through an optional adapter to the MIT-licensed GEO Optimizer package.
- AI visibility measurement can be connected through a separate adapter in a later iteration.

## Workflow

The standard workflow is:

`learn → configure → audit → content → independent review → recommend`

The execution agent submits ordered step results. The audit step can call the GEO Optimizer adapter for the configured site. The content stage moves the workflow to a review gate. The review endpoint requires a separate GEO_REVIEW_TOKEN, distinct from GEO_AGENT_API_TOKEN.

- PASS advances to recommendations.
- NEEDS_REVISION returns the workflow to the content step and preserves reviewer feedback.
- BLOCKED pauses at the current work step; a new submission resumes it.
- REJECTED closes the workflow.

The backend stores step submission history and reviewer decisions. It does not run an LLM autonomously or schedule work in the background.

## Security boundary

- REST agent endpoints require GEO_AGENT_API_TOKEN.
- Reviewer actions require GEO_REVIEW_TOKEN; the tokens must differ.
- MCP stdio is for a trusted local host process; do not expose it to untrusted users.
- The deployment currently uses one organization context per instance.
- API tokens are supplied through environment variables and must not be committed.
- Site audit is allowed only when the site configuration explicitly includes the `audit` action.
- Website publishing is outside the current scope.

## Operator console

The minimal single-page console is served at /. Tokens remain in page memory and are not written to localStorage or sessionStorage. The console uses the same REST authorization checks as other clients.

## Persistence

Tables:
- organization_configs: versioned site configuration.
- workflow_runs: workflow state and submitted step history.
- workflow_reviews: independent review decisions and feedback.
- anomaly_reports: anomaly evidence and review status.
- recommendations: evidence-linked suggested actions and approval status.

For an existing SQLite database, SQLAlchemy create_all creates newly introduced tables. Changes to existing columns in future releases require explicit migrations.
