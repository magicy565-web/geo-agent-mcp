---
name: geo-audit
description: Audit a product page or a Site Builder preview against buyer questions. Trace claims to evidence, give the editor specific repairs, and independently recheck the revision.
---

# GEO product-page audit

Use the supplied page text, HTML export, or saved excerpt. Start with the buyer's question and identify the product and variant it concerns. A page export is sufficient for this workflow. If the user supplied only a URL and the page cannot be read, ask for a copy before making findings.

## Collect evidence

Identify the source file or URL, the capture date or revision when known, and how much of the page is available. Give each material passage a short evidence ID. Copy the exact words and record a locator the reviewer can follow in the same copy, such as a section heading and table row. Keep units, model names and qualifications such as “from” or “up to” with the claim. Keep translated or proposed wording outside the quotation.

Distinguish what the text supports from what still needs a source. When two passages disagree, cite both and request the authoritative specification. An omission in an excerpt establishes only what a buyer can learn from that excerpt. Page copy alone cannot establish crawler access, indexing, AI citations or rankings. Mark these as unmeasured unless you have a separate observation.

## Recommend an edit

For a preview with several buyer questions, use the [buyer-question review](references/buyer-questions.md) to report coverage, route gaps to the editor or product owner, and recheck a revised candidate.

For each material finding, identify the buyer question, cite the evidence IDs, name the passage to edit, and give an acceptance check that another person can perform on revised copy. For missing facts, specify what the editor should verify before adding them. Prioritize edits that would prevent a buyer from choosing the wrong variant or relying on an unsupported claim. When the copy already answers the question clearly, record that finding without manufacturing a change.

## Hand off for independent review

Give a different reviewer the same source copy and the version of the audit being reviewed. The reviewer should locate each quote, check that it supports the stated product, variant and scope, and try each recommendation's acceptance check against the proposed change. Record the evidence IDs checked, a reason and one decision:

- **PASS** when the evidence supports the audit and the proposed changes are verifiable. The decision applies to the audit draft. Implementation and subsequent measurements have their own evidence.
- **NEEDS_REVISION** for a correctable misquote, overclaim or ambiguous acceptance check. Return the affected IDs and the correction needed.
- **BLOCKED** when essential source material is unavailable. **REJECTED** for fabricated or invalid evidence that undermines the audit.

Without a separate reviewer, leave the draft **pending independent review**. Retain prior decisions when revising the draft.

## Optional live technical checks

For a requested technical audit, confirm the site owner has authorized checks on the public URLs in scope. With the GEO MCP service, use `geo_run_site_audit(site_id, workflow_run_id)` for the configured site when its allowed actions include `audit` and the run is at the audit step. Record the provider, URL, observation time, HTTP status and relevant findings, such as robots directives, sitemap discovery or structured data. Respect access restrictions. Record a missing adapter or failed request against the affected technical checks. The standalone audit can still proceed from supplied material. Only the adapter submits a technical audit result to the service workflow.

## Try it on one page

Use the [saved product-page excerpts](references/product-page.md) to answer this buyer's question: Which Pico 2 variant offers wireless connectivity, and what price can I rely on for that variant? Produce the evidence and recommendations before comparing them with the [worked audit](references/audit.json). A separate reviewer can use the same source and audit, then compare their decision with the [review record](references/review.md).
