import json
from copy import deepcopy
from urllib.parse import urlsplit

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from geo_agent.core.database import Base
from geo_agent.core.recommendation_service import (
    create_recommendation,
    list_recommendations,
    suggest_recommendations,
)
from geo_agent.core.review_service import review_workflow
from geo_agent.core.schemas import RecommendationSubmission
from geo_agent.core.visibility_recommendations import visibility_drafts
from geo_agent.core.workflow_service import (
    get_workflow,
    record_observation,
    start_workflow,
    submit_step,
    workflow_results,
)


@pytest.fixture
def observation():
    # Fields match get_active_property and get_overview_kpis in Limelit Open.
    return {
        "observed_at": "2026-12-05T12:00:00Z",
        "result": {
            "provider": "limelit-open",
            "window_days": 30,
            "data_state": "ready",
            "active_property": {"setup": {"data_state": "ready", "has_answers": True}},
            "overview": {
                "window_days": 30,
                "n": 25,
                "low_n": False,
                "targets": [{"target": "chatgpt@openai", "engine": "chatgpt", "access": "api"}],
                "answers_with_mentions": 0,
                "visibility_pct": 0.0,
                "citation_share_pct": 0.0,
                "top_sources": [
                    {
                        "site": "reference.example",
                        "source_type": "informational",
                        "citations": 7,
                        "answers": 5,
                    },
                ],
            },
        },
    }


def test_drafts_are_valid_submissions_with_references_to_the_stored_capture(observation):
    drafts = visibility_drafts(9, "acme", observation, 1)
    assert len(drafts) == 2
    prefix = "/api/v1/workflows/9#/results/observation_history/ai_visibility/1/result/overview/"
    for draft in drafts:
        proposal = RecommendationSubmission.model_validate(draft)
        assert (proposal.workflow_run_id, proposal.site_id) == (9, "acme")
        assert "25 eligible answers over 30 days" in proposal.problem
        assert "chatgpt@openai (api access)" in proposal.problem
        assert all(ref.startswith(prefix) for ref in proposal.evidence)
        for ref in proposal.evidence:
            value = observation["result"]["overview"]
            for key in ref.removeprefix(prefix).split("/"):
                value = value[int(key) if isinstance(value, list) else key]
    assert prefix + "answers_with_mentions" in drafts[0]["evidence"]
    assert prefix + "top_sources/0" in drafts[1]["evidence"]


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("low_n", True),
        ("low_n", None),
        ("n", 0),
        ("n", True),
        ("n", "25"),
        ("window_days", 7),
        ("targets", []),
        ("targets", [{"target": "x", "access": "unknown"}]),
    ],
)
def test_malformed_or_insufficient_overview_is_skipped(observation, key, value):
    observation["result"]["overview"][key] = value
    assert visibility_drafts(9, "acme", observation, 0) == []


@pytest.mark.parametrize("state", ["settling", "stale"])
def test_sample_sufficiency_uses_the_requested_window(observation, state):
    snapshot = observation["result"]
    snapshot.update(data_state=state, window_days=90)
    snapshot["active_property"]["setup"].update(data_state=state, n=0 if state == "stale" else 5)
    overview = snapshot["overview"]
    overview.update(window_days=90, n=25, low_n=False)

    drafts = visibility_drafts(9, "acme", observation, 0)
    assert len(drafts) == 2
    assert all("25 eligible answers over 90 days" in draft["problem"] for draft in drafts)
    for count in (0, 5):
        overview.update(n=count, low_n=True)
        assert visibility_drafts(9, "acme", observation, 0) == []


@pytest.mark.parametrize("state", ["not_set_up", "setup_incomplete", "never_run", "unknown"])
def test_unsupported_setup_states_do_not_generate_drafts(observation, state):
    observation["result"]["data_state"] = state
    observation["result"]["active_property"]["setup"]["data_state"] = state
    assert visibility_drafts(9, "acme", observation, 0) == []


def test_overview_for_multiple_targets_is_never_attributed_to_one_surface(observation):
    observation["result"]["overview"]["targets"].append(
        {"target": "chatgpt@other", "engine": "chatgpt", "access": "scraped"}
    )
    assert visibility_drafts(9, "acme", observation, 0) == []


@pytest.mark.parametrize(
    ("metrics", "evidence_field"),
    [
        ({"citation_share_pct": 15.0}, "answers_with_mentions"),
        ({"answers_with_mentions": 2, "visibility_pct": 8.0}, "citation_share_pct"),
    ],
)
def test_independent_findings_preserve_the_scraped_access_mode(
    observation, metrics, evidence_field
):
    overview = observation["result"]["overview"]
    overview["targets"][0].update(target="chatgpt@other", access="scraped")
    overview.update(metrics)
    [draft] = visibility_drafts(9, "acme", observation, 0)
    assert "chatgpt@other (scraped access)" in draft["problem"]
    assert any(ref.endswith(f"/{evidence_field}") for ref in draft["evidence"])


def test_no_finding_without_zero_mentions_or_confirmed_external_citations(observation):
    overview = observation["result"]["overview"]
    overview.update(answers_with_mentions=1, visibility_pct=4.0, top_sources=[])
    assert visibility_drafts(9, "acme", observation, 0) == []
    # Displayed percentages are rounded; an exact mention count is needed.
    overview.update(
        visibility_pct=0.0,
        top_sources=[
            {"site": "us.example", "source_type": "own", "citations": 2, "answers": 2},
        ],
    )
    assert visibility_drafts(9, "acme", observation, 0) == []


def test_incomplete_or_unsupported_measurement_is_skipped(observation):
    for value in (None, {}, {"result": {"provider": "other"}}, {"result": {"text": "offline"}}):
        assert visibility_drafts(9, "acme", value, 0) == []
    observation["result"]["active_property"]["setup"]["has_answers"] = False
    assert visibility_drafts(9, "acme", observation, 0) == []


def test_submitted_evidence_keeps_its_capture_after_a_later_measurement(observation):
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        run_id = start_workflow(db, "org", "site").id
        for step in ("learn", "configure", "audit", "content"):
            submit_step(db, "org", run_id, step, {}, trusted_audit_result=step == "audit")
        review_workflow(db, "org", run_id, "PASS", "", ["test://review"])
        first = observation["result"]
        first["overview"]["citation_share_pct"] = 20.0
        record_observation(db, "org", run_id, "site", "ai_visibility", first)
        [draft] = suggest_recommendations(db, "org", run_id)
        create_recommendation(db, "org", draft)

        second = deepcopy(first)
        second["window_days"] = 7
        second["overview"].update(
            window_days=7, n=50, answers_with_mentions=10, visibility_pct=20.0,
            targets=[{"target": "another-engine", "access": "scraped"}],
        )
        record_observation(db, "org", run_id, "site", "ai_visibility", second)

    with Session(engine) as db:
        assert suggest_recommendations(db, "org", run_id) == []
        [saved] = list_recommendations(db, "org", "pending_review")
        document = {"results": workflow_results(get_workflow(db, "org", run_id))}
        assert document["results"]["observations"]["ai_visibility"]["result"] == second
        prefix = "/results/observation_history/ai_visibility/0/result/overview/"
        original_values = {}
        for reference in json.loads(saved.evidence_json):
            uri = urlsplit(reference)
            assert uri.path == f"/api/v1/workflows/{run_id}"
            assert uri.fragment.startswith(prefix)
            value = document
            for key in uri.fragment.lstrip("/").split("/"):
                value = value[int(key) if isinstance(value, list) else key]
            original_values[uri.fragment.removeprefix(prefix)] = value
        assert original_values == {
            "window_days": 30,
            "n": 25,
            "targets/0": first["overview"]["targets"][0],
            "answers_with_mentions": 0,
            "visibility_pct": 0.0,
        }
    engine.dispose()
