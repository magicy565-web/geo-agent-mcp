"""Build reviewable drafts from the Limelit overview stored with a workflow."""


def _zero(value: object) -> bool:
    return type(value) in (int, float) and value == 0


def _cited_source_index(sources: object, sample_count: int) -> int | None:
    if not isinstance(sources, list):
        return None
    for index, row in enumerate(sources):
        if not isinstance(row, dict):
            continue
        citations = row.get("citations")
        answers = row.get("answers")
        site = row.get("site")
        if (
            isinstance(site, str)
            and site.strip()
            and row.get("source_type") in ("competitor", "social", "informational", "other")
            and type(citations) is int
            and type(answers) is int
            and 0 < answers <= min(citations, sample_count)
        ):
            return index
    return None


def visibility_drafts(
    run_id: int,
    site_id: str,
    observation: dict | None,
    observation_index: int,
) -> list[dict]:
    if type(observation_index) is not int or observation_index < 0:
        return []
    snapshot = observation.get("result") if isinstance(observation, dict) else None
    if not isinstance(snapshot, dict) or snapshot.get("provider") != "limelit-open":
        return []
    active = snapshot.get("active_property")
    setup = active.get("setup") if isinstance(active, dict) else None
    if not isinstance(setup, dict) or setup.get("has_answers") is not True:
        return []
    # Limelit computes setup state over 30 days. The requested overview may cover a longer window.
    state = snapshot.get("data_state")
    if state not in ("ready", "measured", "settling", "stale") or (
        setup.get("data_state", state) != state
    ):
        return []

    overview = snapshot.get("overview")
    days = snapshot.get("window_days")
    if not isinstance(overview, dict) or type(days) is not int or not 1 <= days <= 365:
        return []
    if type(overview.get("window_days")) is not int or overview["window_days"] != days:
        return []
    count = overview.get("n")
    targets = overview.get("targets")
    if type(count) is not int or count <= 0 or overview.get("low_n") is not False:
        return []
    # Limelit returns aggregate metrics and a list of configured targets, not per-target counts.
    if not isinstance(targets, list) or len(targets) != 1 or not isinstance(targets[0], dict):
        return []
    target = targets[0].get("target")
    access = targets[0].get("access")
    if not isinstance(target, str) or not target.strip() or access not in ("api", "scraped"):
        return []

    evidence = (
        f"/api/v1/workflows/{run_id}#/results/observation_history/"
        f"ai_visibility/{observation_index}/result/overview"
    )
    scope = (
        f"Limelit counted {count} eligible answers over {days} days. "
        f"The target configured at capture was {target[:240]} ({access} access)."
    )
    common = {"workflow_run_id": run_id, "site_id": site_id, "priority": "medium", "risk": "low"}
    context_refs = [f"{evidence}/window_days", f"{evidence}/n", f"{evidence}/targets/0"]
    drafts = []
    mentions = overview.get("answers_with_mentions")
    if type(mentions) is int and mentions == 0 and _zero(overview.get("visibility_pct")):
        drafts.append(
            {
                **common,
                "title": "Review prompts where the brand was absent",
                "problem": f"{scope} None of the counted answers mentioned the brand.",
                "action": (
                    "Inspect the saved prompts and answers in Limelit. Select a relevant prompt, "
                    "check which page answers it, and identify any verifiable product facts the page lacks."
                ),
                "evidence": [
                    *context_refs,
                    f"{evidence}/answers_with_mentions",
                    f"{evidence}/visibility_pct",
                ],
                "acceptance_criteria": (
                    "Record a prompt, its answer, the page reviewed and the supported edit or reason "
                    "to keep it. Compare brand mentions in a later window of the same length and access mode."
                ),
            }
        )
    if _zero(overview.get("citation_share_pct")):
        index = _cited_source_index(overview.get("top_sources"), count)
        if index is not None:
            drafts.append(
                {
                    **common,
                    "title": "Review evidence on pages competing for citations",
                    "problem": (
                        f"{scope} The reported share of citations to the site was 0% at Limelit's "
                        "display precision. At least one external site received a citation."
                    ),
                    "action": (
                        "Inspect an answer citing the recorded external source. Compare the claim "
                        "it supports with the relevant site page and identify any missing primary evidence."
                    ),
                    "evidence": [
                        *context_refs,
                        f"{evidence}/citation_share_pct",
                        f"{evidence}/top_sources/{index}",
                    ],
                    "acceptance_criteria": (
                        "Document the cited answer, the external source, the site page and a verifiable "
                        "source for any proposed change. Compare citation share in an equivalent future window."
                    ),
                }
            )
    return drafts
