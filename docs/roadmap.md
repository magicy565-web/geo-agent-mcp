# Roadmap

## V0.1 — Agent access, learning and configuration
- [x] REST bearer-token access
- [x] MCP access and learning tools
- [x] Versioned GEO skill documents
- [x] Validated organization/site configuration
- [x] SQLite/PostgreSQL database support
- [ ] Full runtime test in a Python environment

## V0.2 — Standard workflow
- [x] Persist workflow runs and ordered step states
- [x] Start, inspect and submit workflow steps through REST and MCP
- [x] Preserve step submission history and timestamps
- [x] Route content work to an independent review gate
- [x] Require GEO Optimizer adapter for the audit step
- [ ] Cancellation and retry controls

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
- [ ] Connect audit and visibility findings to recommendation generation

## Validation status

A local mirror of the current core source and seven focused test files ran 25 tests successfully; Python compileall also passed for the mirrored modules and tests. This is a focused validation run, not a clean install or full test run from a Git clone. The repository currently has no GitHub Actions workflow files or status checks. Full repository pytest/ruff, MCP stdio/HTTP transport, Docker build, and live GEO Optimizer/Limelit integration smoke tests remain pending.
