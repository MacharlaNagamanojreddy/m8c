"""Shared fakes and helpers for the tool tests."""

from dataclasses import dataclass, field
from datetime import UTC, datetime

from app.models import ApprovalRequest, ApprovalStatus, User, Workflow, WorkflowType
from app.tools.errors import ProviderError
from app.tools.providers import OutgoingEmail, SearchHit, SentEmail


@dataclass
class FakeSearch:
    name: str = "fake-search"
    hits: list[SearchHit] = field(default_factory=list)
    error: ProviderError | None = None
    calls: list[tuple[str, int]] = field(default_factory=list)

    def search(self, query: str, max_results: int) -> list[SearchHit]:
        self.calls.append((query, max_results))
        if self.error:
            raise self.error
        return self.hits[:max_results]


@dataclass
class FakeEmail:
    name: str = "fake-mail"
    error: ProviderError | None = None
    sent: list[OutgoingEmail] = field(default_factory=list)

    def send(self, email: OutgoingEmail) -> SentEmail:
        if self.error:
            raise self.error
        self.sent.append(email)
        return SentEmail(
            provider=self.name,
            message_id=f"<msg-{len(self.sent)}@fake>",
            accepted_recipients=[*email.to, *email.cc],
        )


def make_workflow(db, user: User, workflow_type: WorkflowType = WorkflowType.GENERAL) -> Workflow:
    wf = Workflow(
        owner_id=user.id, title="Test workflow", request="Do the thing", workflow_type=workflow_type
    )
    db.add(wf)
    db.flush()
    return wf


def approve(db, approval: ApprovalRequest, user: User) -> None:
    """Stand-in for the approve endpoint (Milestone 7): a person's decision."""
    approval.status = ApprovalStatus.APPROVED
    approval.decided_by_id = user.id
    approval.decided_at = datetime.now(UTC)
    db.flush()


EMAIL_ARGS = {
    "to": ["Client@Example.com"],
    "subject": "Delayed shipment",
    "body": "Hello, your order is delayed by two days.",
}
