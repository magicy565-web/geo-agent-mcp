from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from geo_agent.core.anomaly_service import list_anomalies, report_anomaly, review_anomaly
from geo_agent.core.database import Base
from geo_agent.core.recommendation_service import (
    create_recommendation,
    decide_recommendation,
    list_recommendations,
)
from geo_agent.core.review_service import review_workflow
from geo_agent.core.workflow_service import start_workflow, submit_step


def make_session():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine, expire_on_commit=False)()


def test_anomaly_report_and_independent_resolution():
    db = make_session()
    row = report_anomaly(db, "org-a", {
        "site_id": "site-a", "category": "crawler", "severity": "critical",
        "title": "OAI crawler blocked", "description": "The site returned 403.",
        "evidence": ["https://example.com/robots.txt"],
    })
    assert row.status == "open"
    reviewed = review_anomaly(db, "org-a", row.id, "confirm", "Confirmed in access logs.")
    assert reviewed.status == "confirmed"
    assert len(list_anomalies(db, "org-a", "confirmed")) == 1
    assert list_anomalies(db, "org-b") == []


def test_recommendation_requires_evidence_and_reviewer_decision():
    db = make_session()
    run = start_workflow(db, "org-a", "site-a")
    for step in ("learn", "configure", "audit", "content"):
        run = submit_step(
            db, "org-a", run.id, step, {"step": step},
            trusted_audit_result=(step == "audit"),
        )
    review_workflow(
        db, "org-a", run.id, "PASS", "Content reviewed.",
        ["https://example.com/review-evidence"], "reviewer",
    )
    payload = {
        "site_id": "site-a", "workflow_run_id": run.id,
        "title": "Add product specification page",
        "problem": "Buyer questions are not answered on the site.",
        "action": "Publish a factual specification page.",
        "evidence": ["https://example.com/products"],
        "acceptance_criteria": "Published page includes approved dimensions and materials.",
        "priority": "high", "risk": "low",
    }
    row = create_recommendation(db, "org-a", payload)
    assert row.status == "pending_review"
    approved = decide_recommendation(
        db, "org-a", row.id, "approve", "Evidence and acceptance criteria are adequate."
    )
    assert approved.status == "approved"
    assert len(list_recommendations(db, "org-a", "approved")) == 1
    assert list_recommendations(db, "org-b") == []


def test_recommendation_without_evidence_is_rejected():
    db = make_session()
    run = start_workflow(db, "org-a", "site-a")
    payload = {
        "site_id": "site-a", "workflow_run_id": run.id,
        "title": "Unsupported claim", "problem": "No evidence",
        "action": "Make a claim", "evidence": [],
        "acceptance_criteria": "Should never be accepted.",
        "priority": "medium", "risk": "medium",
    }
    try:
        create_recommendation(db, "org-a", payload)
    except ValueError as exc:
        assert "evidence" in str(exc).lower()
    else:
        raise AssertionError("recommendation without evidence should be rejected")
