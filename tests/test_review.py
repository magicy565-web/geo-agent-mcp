from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from geo_agent.core.database import Base
from geo_agent.core.review_service import get_feedback, review_workflow
from geo_agent.core.workflow_service import get_workflow, start_workflow, submit_step


def make_session():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine, expire_on_commit=False)()


def run_to_review(db):
    run = start_workflow(db, "org-a", "site-a")
    for step in ("learn", "configure", "audit", "content"):
        run = submit_step(
            db, "org-a", run.id, step,
            {"step": step, "evidence": ["test://evidence"]},
            trusted_audit_result=(step == "audit"),
        )
    assert run.current_step == "review"
    return run


def test_independent_review_passes_then_allows_recommendation():
    db = make_session()
    run = run_to_review(db)
    record, status = review_workflow(
        db, "org-a", run.id, "PASS", "Evidence supports the submitted work.",
        ["test://evidence"], "review-agent",
    )
    assert record.decision == "PASS"
    assert status == "running"
    current = get_workflow(db, "org-a", run.id)
    assert current.current_step == "recommend"
    current = submit_step(db, "org-a", run.id, "recommend", {"items": []})
    assert current.status == "completed"


def test_needs_revision_returns_to_content_and_preserves_feedback():
    db = make_session()
    run = run_to_review(db)
    review_workflow(
        db, "org-a", run.id, "NEEDS_REVISION", "Add source evidence for capacity claims.",
        ["test://missing-capacity-proof"], "review-agent",
    )
    current = get_workflow(db, "org-a", run.id)
    assert current.status == "needs_revision"
    assert current.current_step == "content"

    feedback = get_feedback(db, "org-a", run.id)
    assert feedback[0]["decision"] == "NEEDS_REVISION"
    assert "capacity" in feedback[0]["feedback"]

    current = submit_step(db, "org-a", run.id, "content", {"revised": True})
    assert current.status == "running"
    assert current.current_step == "review"


def test_execution_agent_cannot_submit_review_as_a_step():
    db = make_session()
    run = run_to_review(db)
    try:
        submit_step(db, "org-a", run.id, "review", {"decision": "PASS"})
    except ValueError as exc:
        assert "reviewer endpoint" in str(exc)
    else:
        raise AssertionError("review must be reserved for an independent reviewer")
