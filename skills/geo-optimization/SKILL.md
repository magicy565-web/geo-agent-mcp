# GEO Optimization Recommendations

## Recommendation format
Every recommendation must be linked to a workflow that has passed independent content review. Identify:
- The affected site and page.
- The observed issue and supporting evidence.
- Why the issue matters to discovery, understanding or citation.
- A concrete, scoped action.
- Priority and implementation risk.
- Acceptance criteria and a verification method.

## Prioritization
Prioritize crawl blockers and factual errors before content expansion. Prefer improvements that help real buyers understand products, capabilities, limitations and evidence. Avoid promising rankings or guaranteed ChatGPT citations.

## Submission
At the `recommend` step, call `geo_suggest_recommendations(run_id)` to inspect drafts from saved measurements. Read a draft's evidence by requesting the workflow and following the JSON pointer after `#`. Check the proposed action, priority and risk against the site context before submitting. An empty list means the available records produced no eligible draft.

Use `geo_create_recommendation` only when the workflow is at the `recommend` step. Include the workflow_run_id, at least one evidence reference, and testable acceptance criteria. Recommendations enter pending review and require independent approval before implementation.

## Approval
Treat content and configuration changes as drafts. Do not publish changes or alter production systems unless an explicit permission and approval path exists.
