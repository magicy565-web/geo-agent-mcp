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

## V0.5 — Recommendations and audit integration
- [x] Evidence-linked recommendations
- [x] Priority, risk and acceptance criteria
- [x] Independent approve / reject decision
- [x] Optional GEO Optimizer site-audit adapter
- [x] Minimal operator console
- [ ] Integrate Limelit AI visibility measurement adapter
- [ ] Connect audit and monitoring findings to recommendation generation

## Validation status

Source code and focused tests have been added. The test suite has not yet been executed in a real Python environment in this session. Do not treat these milestones as production-verified until runtime tests and a deployment smoke test pass.
