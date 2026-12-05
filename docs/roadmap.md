# Roadmap

## V0.1 — Agent access, learning and configuration
- [x] REST bearer-token access
- [x] MCP access and learning tools
- [x] Versioned GEO skill documents
- [x] Validated organization/site configuration
- [x] SQLite/PostgreSQL database support
- [x] Full runtime test in a clean Python environment

## V0.2 — Standard workflow
- [x] Persist workflow runs and ordered step states
- [x] Start, inspect and submit workflow steps through REST and MCP
- [x] Preserve step submission history and timestamps
- [x] Route content work to an independent review gate
- [x] Require GEO Optimizer adapter for the audit step
- [x] Cancellation and retry controls in the console, REST API and MCP

## V0.3 — Independent review and feedback
- [x] Separate reviewer token from agent token
- [x] PASS / NEEDS_REVISION / BLOCKED / REJECTED decisions
- [x] Feedback history and agent feedback retrieval
- [x] Resubmit revised content and review again

## V0.4 — Anomaly review
- [x] Agent anomaly reporting
- [x] Severity, evidence and status tracking
- [x] Independent confirm / dismiss / resolve decisions

## V0.5 — Recommendations and integrations
- [x] Evidence-linked recommendations
- [x] Priority, risk and acceptance criteria
- [x] Independent approve / reject decision
- [x] Optional GEO Optimizer site-audit adapter
- [x] Optional Limelit Open visibility adapter
- [x] Minimal operator console
- [x] Generate evidence-linked recommendation drafts from stored audit and visibility findings

## Validation status

The GitHub Actions test workflow installs the package on Python 3.11 and 3.12, checks dependencies and lint, and runs the full test suite outside the checkout. The suite exercises REST endpoints, MCP tools over stdio, and the Limelit adapter against a local MCP HTTP test server.

Local verification on Windows with Python 3.11.18 and 3.12.14 passed all 80 tests on each version against the installed wheel. This includes previewing a suggestion, submitting it for review, and resolving its evidence after a later measurement. Ruff and `pip check` passed on both versions. Earlier checks covered the console controls in Edge against SQLite, and concurrent cancellation, review rollback and retry on PostgreSQL 16.2.

Deployment checks still pending include building the Docker image, auditing an authorized site with GEO Optimizer, and measuring a configured property on a live Limelit deployment.
