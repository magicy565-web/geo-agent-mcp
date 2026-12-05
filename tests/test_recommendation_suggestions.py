import json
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
from geo_agent.core.workflow_service import start_workflow, submit_step, workflow_results


@pytest.fixture
def db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        yield session
    engine.dispose()


def run_to_review(db, audit):
    run = start_workflow(db, "org", "site")
    for step in ("learn", "configure", "audit", "content"):
        submit_step(
            db, "org", run.id, step, audit if step == "audit" else {},
            trusted_audit_result=step == "audit",
        )
    return run


def test_suggestions_require_the_current_org_and_a_passed_active_run(db):
    run = run_to_review(db, {"recommendations": ["Add an author byline."]})
    with pytest.raises(LookupError):
        suggest_recommendations(db, "another-org", run.id)
    with pytest.raises(ValueError, match="review passes"):
        suggest_recommendations(db, "org", run.id)
    review_workflow(db, "org", run.id, "PASS", "", ["test://review"])
    submit_step(db, "org", run.id, "recommend", {})
    with pytest.raises(ValueError, match="review passes"):
        suggest_recommendations(db, "org", run.id)


def test_drafts_reference_original_items_and_can_be_submitted_for_review(db):
    audit = {
        "provider": "geo-optimizer-skill",
        "recommendations": [
            None, " ", "Add a product specification page.", "ADD  a product specification page.",
            {}, "A" * 5001, "Document production lead times.",
        ],
    }
    run = run_to_review(db, audit)
    review_workflow(db, "org", run.id, "PASS", "", ["test://review"])
    initial_results = run.results_json
    drafts = suggest_recommendations(db, "org", run.id)
    assert [draft["action"] for draft in drafts] == [
        "Add a product specification page.", "Document production lead times.",
    ]
    assert drafts == suggest_recommendations(db, "org", run.id)
    assert run.results_json == initial_results
    assert list_recommendations(db, "org") == []

    for draft in drafts:
        assert set(draft) == set(RecommendationSubmission.model_fields)
        payload = RecommendationSubmission.model_validate(draft)
        uri = urlsplit(payload.evidence[0])
        assert uri.path == f"/api/v1/workflows/{run.id}"
        value = {"results": workflow_results(run)}
        for segment in uri.fragment.lstrip("/").split("/"):
            value = value[int(segment)] if isinstance(value, list) else value[segment]
        assert value == payload.action
        row = create_recommendation(db, "org", payload.model_dump())
        assert row.status == "pending_review"
        assert json.loads(row.evidence_json) == payload.evidence


@pytest.mark.parametrize("shape", ["current", "latest_only", "legacy"])
def test_old_and_new_audit_shapes_resolve_to_the_saved_entry(db, shape):
    actions = ["x" * 260, *(f"Action {i}" for i in range(12))]
    submission = {"result": {"recommendations": actions}, "submitted_at": "2025-01-01"}
    stale = {"result": {"recommendations": ["An older finding"]}}
    if shape == "current":
        entry = {"latest": submission, "submissions": [stale, submission]}
        expected_path = "submissions/1/result"
    elif shape == "latest_only":
        entry = {"latest": submission}
        expected_path = "latest/result"
    else:
        entry = submission
        expected_path = "result"
    run = run_to_review(db, {})
    review_workflow(db, "org", run.id, "PASS", "", ["test://review"])
    run.results_json = json.dumps({"audit": entry})
    db.commit()

    drafts = suggest_recommendations(db, "org", run.id)
    assert [draft["action"] for draft in drafts] == actions[:10]
    assert len(drafts[0]["title"]) == 240
    assert drafts[0]["evidence"] == [
        f"/api/v1/workflows/{run.id}#/results/audit/{expected_path}/recommendations/0"
    ]


@pytest.mark.parametrize("entry", [
    None, {"latest": {"result": {"recommendations": "wrong type"}}},
    {"result": {"error": "timeout", "recommendations": ["Try later"]}},
    {"result": {"provider": "unrelated", "recommendations": ["Unrelated report"]}},
])
def test_missing_failed_or_malformed_audits_generate_no_drafts(db, entry):
    run = run_to_review(db, {})
    review_workflow(db, "org", run.id, "PASS", "", ["test://review"])
    run.results_json = json.dumps({"audit": entry})
    db.commit()
    assert suggest_recommendations(db, "org", run.id) == []
