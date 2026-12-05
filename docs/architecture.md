# Architecture

## Product boundary

GEO Agent MCP is a small, standalone GEO work backend. It is not a website builder, a general-purpose autonomous agent platform, or a multi-tenant SaaS control plane.

## Runtime

- FastAPI provides the REST API and minimal operator console.
- MCP stdio exposes learning, configuration, workflow, feedback, anomaly, recommendation, audit and visibility tools to a trusted local agent host.
- SQLAlchemy persists configuration, workflow runs, reviews, anomalies and recommendations.
- SQLite is the local default; PostgreSQL is supported through DATABASE_URL.
- GEO technical auditing is integrated through an optional adapter to the MIT-licensed GEO Optimizer package.
- AI visibility measurement is integrated through an optional remote MCP adapter to Limelit Open.

## Workflow

The standard workflow is:

`learn → configure → audit → content → independent review → recommend`

The execution agent submits ordered step results. The audit step can call the GEO Optimizer adapter for the configured site; direct agent-submitted audit results are rejected. The optional Limelit visibility observation can run after audit and is stored alongside workflow results without changing the step order. The content stage moves the workflow to a review gate.

- PASS advances to recommendations.
- NEEDS_REVISION returns the workflow to the content step and preserves reviewer feedback.
- BLOCKED pauses at the current work step; a new submission resumes it.
- REJECTED closes the workflow.

An agent can cancel a running, blocked or revision-requested workflow. Cancellation keeps the current step and records the previous status in `results.workflow_controls`. Repeating a cancellation returns the cancelled run. A retry restores that step and status, including any outstanding review. Each transition records its UTC timestamp.

Workflow writes use the existing `updated_at` value for optimistic concurrency control. An audit or visibility request already in flight can finish at its provider, but its result is discarded if the workflow changed in the meantime.

The backend stores step submission history and reviewer decisions. It does not run an LLM autonomously or schedule work in the background.

## Measurement integrity

At the recommendation step, the preview reads up to ten distinct GEO Optimizer actions in provider order. It also checks the latest Limelit overview for zero brand mentions or a reported zero share of site citations with evidence of external citations. These checks require a measured window with a single configured target and sufficient samples according to Limelit. Each draft references the stored values used to produce it.

Visibility measurements retain their original position in `results.observation_history.ai_visibility`. Evidence links remain valid after remeasurement. For an older run that retained only its latest observation, that observation has index zero. Clients can continue to read the current measurement from `results.observations.ai_visibility`.

- Limelit target access modes are retained as returned.
- API model-with-search measurements and scraped consumer-surface measurements must not be averaged together.
- Every reported percentage should include its answer sample count and time window.
- An empty/unconfigured Limelit instance is reported as a setup state, not as zero visibility.
- GEO audit scores and visibility snapshots are diagnostic observations, not guaranteed ranking probabilities.

## Security boundary

- REST agent endpoints require GEO_AGENT_API_TOKEN.
- Reviewer actions require GEO_REVIEW_TOKEN; the tokens must differ.
- MCP stdio is for a trusted local host process; do not expose it to untrusted users.
- The deployment currently uses one organization context per instance.
- API tokens are supplied through environment variables and must not be committed.
- Site audit is allowed only when the site configuration explicitly includes the `audit` action.
- Limelit credentials are read from environment variables and are not returned to agents.
- Website publishing is outside the current scope.

## Operator console

The minimal single-page console is served at /. Tokens remain in page memory and are not written to localStorage or sessionStorage. The console uses the same REST authorization checks as other clients.

## Persistence

Tables:
- organization_configs: versioned site configuration.
- workflow_runs: workflow state, submitted step history and optional observations.
- workflow_reviews: independent review decisions and feedback.
- anomaly_reports: anomaly evidence and review status.
- recommendations: evidence-linked suggested actions and approval status.

For an existing SQLite database, SQLAlchemy create_all creates newly introduced tables. Changes to existing columns in future releases require explicit migrations.
