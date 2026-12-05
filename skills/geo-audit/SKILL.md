# GEO Site Audit

## Workflow
1. Confirm the organization owns or is authorized to audit the website.
2. Read the configured site URL and allowed actions.
3. Run the audit only when the workflow is waiting at the `audit` step.
4. Use `geo_run_site_audit(site_id, workflow_run_id)` to invoke the optional GEO Optimizer adapter. The tool runs against the configured site and submits the result to the workflow.
5. Inspect the returned HTTP status, crawler access, robots directives, sitemap/llms discovery, structured data, content signals, citability findings and recommendations.
6. Record each material finding with page URL, observed evidence, timestamp, severity and suggested remediation.
7. Separate confirmed failures from recommendations and unknowns.

## If the adapter is unavailable
Do not pretend an audit ran. Report the missing optional dependency or unavailable service as a blocker, and ask the operator to install/enable the adapter.

## Safety
Only audit public URLs in the authorized site scope. Do not attempt to bypass authentication, WAF restrictions, or access controls. The site configuration must explicitly permit the `audit` action.
