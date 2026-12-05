# GEO Visibility Measurement

## Purpose
Measure whether the organization appears in AI answer-engine responses and which sources those engines cite. Visibility measurements are observations, not a guarantee of future ChatGPT inclusion.

## Limelit integration
When Limelit Open is configured, call `geo_measure_visibility(site_id, workflow_run_id, days)` after the site's technical audit. The tool connects to the configured Limelit Streamable HTTP MCP endpoint and records the returned snapshot on the workflow.

## Measurement rules
- Read the active property and target configuration first.
- Preserve each target's engine, provider, model and access mode.
- Keep `api` model-with-search measurements separate from `scraped` consumer-surface measurements. Never average them into one figure.
- Report the answer sample count (`n`) with every visibility percentage.
- Keep the measurement window, observation timestamp and provider provenance.
- If Limelit reports that no answers are available, report the setup state; do not invent zero visibility.
- Use top cited sources and competitor results to identify content and authority gaps.
- Do not interpret an API response as proof of what a consumer sees in ChatGPT.

## If Limelit is unavailable
Do not fabricate a visibility result. Record a blocker or anomaly and continue only with the GEO evidence that is available.
