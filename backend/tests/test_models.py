"""Schema-level guarantees: constraints, cascades and indexes behave as designed."""

import pytest
from alembic.config import Config
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError

from alembic import command
from app.models import (
    AgentRole,
    ApprovalRequest,
    AuditLog,
    Task,
    ToolExecution,
    Workflow,
    WorkflowEvent,
    WorkflowStatus,
    WorkflowStep,
)
from tests.conftest import BACKEND_DIR
from tests.factories import make_user


def _workflow(db, owner, **kw) -> Workflow:
    wf = Workflow(
        owner_id=owner.id, title="Prepare Q3 review", request="Prepare my Q3 review", **kw
    )
    db.add(wf)
    db.flush()
    return wf


def _step(db, wf, position=0) -> WorkflowStep:
    step = WorkflowStep(
        workflow_id=wf.id, position=position, name="Draft email", agent=AgentRole.EXECUTION
    )
    db.add(step)
    db.flush()
    return step


def test_models_match_migrations(migrated_engine):
    """Fails if a model changed without a migration."""
    command.check(Config(str(BACKEND_DIR / "alembic.ini")))


def test_defaults_are_applied(db):
    wf = _workflow(db, make_user(db))
    db.refresh(wf)
    assert wf.status == WorkflowStatus.DRAFT
    assert wf.workflow_type.value == "general"
    assert wf.created_at is not None and wf.updated_at is not None


def test_check_constraint_rejects_unknown_status(db):
    wf = _workflow(db, make_user(db))
    with pytest.raises(IntegrityError, match="ck_workflows_workflow_status"):
        with db.begin_nested():
            db.execute(text("UPDATE workflows SET status = 'hacked' WHERE id = :id"), {"id": wf.id})


def test_step_positions_are_unique_per_workflow(db):
    wf = _workflow(db, make_user(db))
    _step(db, wf, 0)
    with pytest.raises(IntegrityError):
        with db.begin_nested():
            _step(db, wf, 0)


def test_only_one_pending_approval_per_step(db):
    user = make_user(db)
    wf = _workflow(db, user)
    step = _step(db, wf)

    def approval(status="pending"):
        return ApprovalRequest(
            owner_id=user.id,
            workflow_id=wf.id,
            step_id=step.id,
            action="send_email",
            title="Send email",
            reason="Sends an external email",
            status=status,
        )

    db.add(approval(status="rejected"))
    db.add(approval())
    db.flush()  # a decided approval plus one pending is fine
    with pytest.raises(IntegrityError, match="uq_approval_requests_pending_step"):
        with db.begin_nested():
            db.add(approval())
            db.flush()


def test_idempotency_key_is_unique(db):
    user = make_user(db)
    db.add(ToolExecution(owner_id=user.id, tool_name="send_email", idempotency_key="k1"))
    db.flush()
    with pytest.raises(IntegrityError):
        with db.begin_nested():
            db.add(ToolExecution(owner_id=user.id, tool_name="send_email", idempotency_key="k1"))
            db.flush()


def test_events_are_strictly_ordered(db):
    wf = _workflow(db, make_user(db))
    for i in range(3):
        db.add(WorkflowEvent(workflow_id=wf.id, event_type="step", message=f"event {i}"))
        db.flush()
    db.refresh(wf)
    assert [e.message for e in wf.events] == ["event 0", "event 1", "event 2"]


def test_deleting_user_cascades_owned_data_but_keeps_audit_trail(db):
    user = make_user(db)
    wf = _workflow(db, user)
    _step(db, wf)
    db.add(Task(owner_id=user.id, workflow_id=wf.id, title="Follow up"))
    db.add(AuditLog(user_id=user.id, action="auth.login"))
    db.flush()
    user_id = user.id

    db.delete(user)
    db.flush()
    db.expire_all()

    assert db.scalar(select(Workflow).where(Workflow.owner_id == user_id)) is None
    assert db.scalar(select(WorkflowStep)) is None
    assert db.scalar(select(Task).where(Task.owner_id == user_id)) is None
    log = db.scalar(select(AuditLog).where(AuditLog.action == "auth.login"))
    assert log is not None and log.user_id is None


def test_deleting_workflow_keeps_tasks_it_created(db):
    user = make_user(db)
    wf = _workflow(db, user)
    task = Task(owner_id=user.id, workflow_id=wf.id, title="Follow up")
    db.add(task)
    db.flush()
    db.delete(wf)
    db.flush()
    db.refresh(task)
    assert task.workflow_id is None
