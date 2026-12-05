# GEO Review

## Review requirements
Review execution results independently from the agent that produced them. Use the separate reviewer credential and reviewer REST endpoints; do not ask the execution agent to approve its own work.

Check:
- Evidence supports each factual claim.
- Observations include URLs, timestamps and collection method.
- API sampling is not presented as consumer ChatGPT search results.
- Scores are not described as guaranteed ranking or inclusion probabilities.
- Recommendations are actionable, scoped and reversible.
- Unknown or unverified facts are explicitly marked.

## Outcomes
- PASS: evidence and acceptance criteria are satisfied. A passing decision must include at least one evidence reference.
- NEEDS_REVISION: correctable gaps remain; provide precise feedback for the agent.
- BLOCKED: required access or evidence is unavailable; state what is needed to resume.
- REJECTED: material fabrication, unsafe action or invalid evidence.

A non-passing decision must include feedback. Preserve the review trail and do not overwrite earlier decisions.
