from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from geo_agent.core.database import Base
from geo_agent.core.workflow_service import get_workflow, start_workflow, submit_step


def make_session():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine, expire_on_commit=False)()


def test_workflow_advances_in_order_and_is_organization_scoped():
    db = make_session()
    run = start_workflow(db, "org-a", "site-a")
    assert run.current_step == "learn"
    run = submit_step(db, "org-a", run.id, "learn", {"ok": True})
    assert run.current_step == "configure"
    assert get_workflow(db, "org-b", run.id) is None


def test_workflow_rejects_out_of_order_step():
    db = make_session()
    run = start_workflow(db, "org-a", "site-a")
    try:
        submit_step(db, "org-a", run.id, "audit", {"ok": True})
    except ValueError as exc:
        assert "Expected step" in str(exc)
    else:
        raise AssertionError("out-of-order step should be rejected")
