# Review a preview against buyer questions

Freeze the original questions before reading the candidate. Include the purchase conditions in each question (such as market, use, model or colour). Distinguish discovery questions from named-product lookups when both are present. Keep the same questions across revisions.

Read the buyer-visible page first. For each question record the answer a buyer could give, the page location and the shortest literal excerpt that supports it. Check claims against the supplied, publishable product evidence. A fact available only to the reviewer is still missing from the page. Trace each number to its model, unit and measurement conditions. A previous AI answer or a link to the right domain does not verify a specification.

| Result | Decision |
| --- | --- |
| Complete | The page answers all material parts within the stated scope, and the supplied evidence supports its claims. |
| Partial | At least one material part is supported. Identify the remaining condition, comparison or parameter. |
| Missing | No usable answer was found in the inspected scope. Record the locations inspected. |
| Conflict | The candidate contradicts an applicable source or contains incompatible claims. Quote both sides and identify their scopes. Request clarification if the authoritative value is unresolved. |

Give the editor one actionable finding per underlying issue, listing all affected question IDs. Specify where to edit, the proposed change and what an independent reviewer should be able to answer after the edit. Send unresolved product facts to the product owner with a precise question. Preserve relevant limitations such as case dimensions or live stock. Record a complete answer without asking for cosmetic edits.

For a private handoff, record the candidate page and revision, fixed panel, question IDs, results, evidence and any open actions. Report complete / all questions, including partial, missing and conflict cases in the denominator. When a candidate or required source cannot be read, mark the run incomplete and explain the missing input. A coverage fraction describes these questions on this preview. Actual AI citations and keyword positions require separate live observations.

## Return the findings to OpenMaus

Use the existing Builder review task when available. Read the candidate via `getReviewCoverage` with the project, page and current `sourceHash`; follow `nextOffset` until complete. Retain the same hash on the report. Put the question ID, answerability and edit/check in the GEO observations or findings. Include literal candidate HTML in `quote`; for an omission quote the closest relevant heading or row and record the scope inspected. In `basis` identify the supporting product source or the specific confirmation still needed. Limit material shared with the Builder to facts authorized for that project. Keep existing SEO checks and the page's intended indexing in the release review.

Return material errors via `reviewSiteVersion` with `changes_requested`, the owning stage and a testable fix. Have a different reviewer read the new candidate, answer the same questions and compare the disputed evidence before closing the finding. Reopen it if a unit, variant or qualifier changed incorrectly. Some buyer questions legitimately require a supplier or airline response: a partial answer can be acceptable for release if that limitation is plain and the purchase claim is supported. Make the release decision separately from the coverage count.

For a single-page offline handoff, the optional [coverage checker](../scripts/buyer_coverage.py) checks question IDs, revision and literal evidence, then counts the reviewer's decisions. Call it with a JSON list of questions (`id`, `question`), the candidate HTML file, and a review JSON object with `page_sha256` and `answers`. Each answer has `id`, the actual buyer-facing `answer`, `status` (complete, partial, missing or conflict), `location`, `quote` and `basis`. For an open item also include `owner`, `action` and `acceptance`. The SHA-256 here covers the bytes of one page; OpenMaus issues a separate hash for the candidate bundle. Semantic checks, visibility and product scope belong to the independent reviewer.
