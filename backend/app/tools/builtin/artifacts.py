"""Tools that turn the model's content into validated, structured artifacts.

The language model writes the content (as the tool's arguments, in the agent layer); these
tools check it against a strict schema, apply business rules and render a canonical form.
None of them contacts the outside world: a draft is a draft, never a sent email.
"""

from typing import Literal

from pydantic import AwareDatetime, EmailStr, Field, HttpUrl, field_validator, model_validator

from app.tools.base import ToolContext, ToolInput, ToolOutput, ToolSpec

# --- generate_email_draft --------------------------------------------------------------


def _no_line_breaks(value: str) -> str:
    # Blocks header injection (a newline in a subject could add Bcc: or other headers).
    if "\r" in value or "\n" in value:
        raise ValueError("Must be a single line.")
    return value


class GenerateEmailDraftInput(ToolInput):
    to: list[EmailStr] = Field(default_factory=list, max_length=10)
    cc: list[EmailStr] = Field(default_factory=list, max_length=10)
    subject: str = Field(min_length=1, max_length=200)
    body: str = Field(min_length=1, max_length=20_000)

    @field_validator("subject")
    @classmethod
    def _subject(cls, value: str) -> str:
        return _no_line_breaks(value)


class GenerateEmailDraftOutput(ToolOutput):
    status: Literal["draft"] = "draft"
    sent: Literal[False] = False
    to: list[str]
    cc: list[str]
    subject: str
    body: str
    word_count: int
    missing: list[str]
    note: str = "Draft only. Nothing was sent."


def generate_email_draft(
    ctx: ToolContext, args: GenerateEmailDraftInput
) -> GenerateEmailDraftOutput:
    missing = [] if args.to else ["recipient"]
    return GenerateEmailDraftOutput(
        to=[str(a) for a in args.to],
        cc=[str(a) for a in args.cc],
        subject=args.subject,
        body=args.body.strip(),
        word_count=len(args.body.split()),
        missing=missing,
    )


# --- create_meeting_agenda -------------------------------------------------------------


class AgendaItem(ToolInput):
    topic: str = Field(min_length=1, max_length=200)
    minutes: int = Field(ge=1, le=240)
    owner: str | None = Field(default=None, max_length=120)
    notes: str | None = Field(default=None, max_length=1000)


class CreateMeetingAgendaInput(ToolInput):
    title: str = Field(min_length=1, max_length=200)
    objective: str = Field(min_length=1, max_length=1000)
    duration_minutes: int = Field(ge=5, le=480)
    scheduled_for: AwareDatetime | None = None
    attendees: list[str] = Field(default_factory=list, max_length=50)
    items: list[AgendaItem] = Field(min_length=1, max_length=30)
    preparation_notes: list[str] = Field(default_factory=list, max_length=30)
    action_items: list[str] = Field(default_factory=list, max_length=30)

    @model_validator(mode="after")
    def _agenda_fits_the_meeting(self) -> "CreateMeetingAgendaInput":
        planned = sum(item.minutes for item in self.items)
        if planned > self.duration_minutes:
            raise ValueError(
                f"Agenda items total {planned} minutes but the meeting is "
                f"{self.duration_minutes} minutes."
            )
        return self


class CreateMeetingAgendaOutput(ToolOutput):
    title: str
    objective: str
    scheduled_for: str | None
    duration_minutes: int
    attendees: list[str]
    items: list[AgendaItem]
    planned_minutes: int
    unallocated_minutes: int
    preparation_notes: list[str]
    action_items: list[str]
    summary_template: str


def create_meeting_agenda(
    ctx: ToolContext, args: CreateMeetingAgendaInput
) -> CreateMeetingAgendaOutput:
    planned = sum(i.minutes for i in args.items)
    lines = [
        f"# {args.title} - meeting summary",
        "",
        f"**Objective:** {args.objective}",
        "**Date:** ",
        f"**Attendees:** {', '.join(args.attendees) if args.attendees else ''}",
        "",
        "## Discussion",
        *[f"- **{i.topic}** ({i.minutes} min): " for i in args.items],
        "",
        "## Decisions",
        "- ",
        "",
        "## Action items",
        *(["- [ ] " + a for a in args.action_items] or ["- [ ] "]),
        "",
        "## Open questions",
        "- ",
    ]
    return CreateMeetingAgendaOutput(
        title=args.title,
        objective=args.objective,
        scheduled_for=args.scheduled_for.isoformat() if args.scheduled_for else None,
        duration_minutes=args.duration_minutes,
        attendees=args.attendees,
        items=args.items,
        planned_minutes=planned,
        unallocated_minutes=args.duration_minutes - planned,
        preparation_notes=args.preparation_notes,
        action_items=args.action_items,
        summary_template="\n".join(lines),
    )


# --- generate_report -------------------------------------------------------------------


class Finding(ToolInput):
    claim: str = Field(min_length=1, max_length=1000)
    status: Literal["verified", "assumption"]
    sources: list[HttpUrl] = Field(default_factory=list, max_length=10)

    @model_validator(mode="after")
    def _verified_needs_a_source(self) -> "Finding":
        # "Verified" is a claim about evidence: without a source it is only an assumption.
        if self.status == "verified" and not self.sources:
            raise ValueError("A verified finding must cite at least one source URL.")
        return self


class ReportSection(ToolInput):
    heading: str = Field(min_length=1, max_length=200)
    content: str = Field(min_length=1, max_length=10_000)


class GenerateReportInput(ToolInput):
    title: str = Field(min_length=1, max_length=200)
    summary: str = Field(min_length=1, max_length=3000)
    sections: list[ReportSection] = Field(default_factory=list, max_length=20)
    findings: list[Finding] = Field(default_factory=list, max_length=50)
    open_questions: list[str] = Field(default_factory=list, max_length=20)


class GenerateReportOutput(ToolOutput):
    title: str
    verified_count: int
    assumption_count: int
    sources: list[str]
    markdown: str


def generate_report(ctx: ToolContext, args: GenerateReportInput) -> GenerateReportOutput:
    sources: list[str] = []
    for finding in args.findings:
        for url in finding.sources:
            if str(url) not in sources:
                sources.append(str(url))

    verified = [f for f in args.findings if f.status == "verified"]
    assumptions = [f for f in args.findings if f.status == "assumption"]

    def numbered(finding: Finding) -> str:
        refs = "".join(f" [{sources.index(str(u)) + 1}]" for u in finding.sources)
        return f"- {finding.claim}{refs}"

    parts = [f"# {args.title}", "", "## Summary", args.summary]
    for section in args.sections:
        parts += ["", f"## {section.heading}", section.content]
    if verified:
        parts += ["", "## Verified findings (backed by a cited source)", *map(numbered, verified)]
    if assumptions:
        parts += ["", "## Assumptions (not verified)", *map(numbered, assumptions)]
    if args.open_questions:
        parts += ["", "## Open questions", *[f"- {q}" for q in args.open_questions]]
    if sources:
        parts += ["", "## Sources", *[f"{i}. {url}" for i, url in enumerate(sources, 1)]]

    return GenerateReportOutput(
        title=args.title,
        verified_count=len(verified),
        assumption_count=len(assumptions),
        sources=sources,
        markdown="\n".join(parts),
    )


GENERATE_EMAIL_DRAFT = ToolSpec(
    name="generate_email_draft",
    description=(
        "Validate and store an email draft (recipients, subject, body). Creates a draft only; "
        "it never sends anything."
    ),
    input_model=GenerateEmailDraftInput,
    output_model=GenerateEmailDraftOutput,
    handler=generate_email_draft,
    permission="drafts:write",
)

CREATE_MEETING_AGENDA = ToolSpec(
    name="create_meeting_agenda",
    description=(
        "Build a meeting agenda with timed items, preparation notes, an action-item checklist "
        "and a summary template. Item minutes must fit within the meeting length."
    ),
    input_model=CreateMeetingAgendaInput,
    output_model=CreateMeetingAgendaOutput,
    handler=create_meeting_agenda,
    permission="drafts:write",
)

GENERATE_REPORT = ToolSpec(
    name="generate_report",
    description=(
        "Assemble a structured report. Findings are marked verified (must cite a source URL) "
        "or assumption, and are listed separately with numbered sources."
    ),
    input_model=GenerateReportInput,
    output_model=GenerateReportOutput,
    handler=generate_report,
    permission="drafts:write",
)
