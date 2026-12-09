import { ChevronRight, Workflow as WorkflowIcon } from "lucide-react";
import { motion } from "motion/react";
import { useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router";

import { SelectField, TextAreaField } from "../components/fields";
import FormAlert from "../components/FormAlert";
import { Badge, Button, Card, CardHeader, EmptyState, ErrorBanner, PageHeader, Pagination, cn } from "../components/ui";
import { useAsync } from "../hooks/useAsync";
import { useCanWrite, READ_ONLY_HINT } from "../hooks/useCanWrite";
import { formatRelative } from "../lib/format";
import { options, WORKFLOW_STATUS, WORKFLOW_TYPE } from "../lib/labels";
import { toApiError } from "../services/api";
import { createWorkflow, listWorkflows } from "../services/workflows";
import type { WorkflowStatus, WorkflowType } from "../types/api";

const PAGE_SIZE = 15;

type StatusFilter = "all" | WorkflowStatus;
const STATUS_FILTERS = [{ value: "all" as const, label: "All statuses" }, ...options(WORKFLOW_STATUS)];

const EXAMPLES: { type: WorkflowType; text: string }[] = [
  { type: "email_draft", text: "Draft a polite follow-up to Acme about the delayed March shipment." },
  { type: "meeting_prep", text: "Prepare an agenda and notes for Thursday's quarterly review with finance." },
  { type: "task_management", text: "Plan next week: finish the vendor contract, book the offsite, review Q3 budget." },
];

function NewWorkflowCard({ onCreated }: { onCreated: (id: string) => void }) {
  const canWrite = useCanWrite();
  const [request, setRequest] = useState("");
  const [type, setType] = useState<WorkflowType>("general");
  const [error, setError] = useState<string | null>(null);
  const [fieldError, setFieldError] = useState<string | undefined>();
  const [saving, setSaving] = useState(false);

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (request.trim().length < 3) {
      setFieldError("Describe the task in at least a few words.");
      return;
    }
    setSaving(true);
    setError(null);
    try {
      const wf = await createWorkflow({ request, workflow_type: type });
      onCreated(wf.id);
    } catch (err) {
      const apiError = toApiError(err);
      const fields = apiError.fieldErrors();
      if (fields.request) setFieldError(fields.request);
      else setError(apiError.message);
      setSaving(false);
    }
  }

  return (
    <Card>
      <CardHeader title="New workflow" description="Describe the business task. It is saved as a draft you can plan, review and run." />
      <form onSubmit={submit} className="space-y-4 px-5 py-4" noValidate>
        {error && <FormAlert>{error}</FormAlert>}
        <TextAreaField
          label="Request"
          value={request}
          onChange={(e) => {
            setRequest(e.target.value);
            setFieldError(undefined);
          }}
          error={fieldError}
          maxLength={4000}
          rows={3}
          placeholder="e.g. Draft a follow-up email to Acme about the delayed shipment"
        />
        <div className="flex flex-wrap gap-2">
          {EXAMPLES.map((ex) => (
            <button
              key={ex.text}
              type="button"
              onClick={() => {
                setRequest(ex.text);
                setType(ex.type);
                setFieldError(undefined);
              }}
              className="btn-glass rounded-full px-3 py-1 text-xs text-ink-muted hover:text-ink"
            >
              {WORKFLOW_TYPE[ex.type]} example
            </button>
          ))}
        </div>
        <div className="flex flex-wrap items-end justify-between gap-3">
          <SelectField label="Type" value={type} options={options(WORKFLOW_TYPE)} onChange={setType} className="w-52" />
          <Button type="submit" variant="primary" disabled={saving || !canWrite} title={canWrite ? undefined : READ_ONLY_HINT}>
            {saving ? "Creating…" : "Create workflow"}
          </Button>
        </div>
      </form>
    </Card>
  );
}

export default function WorkflowsPage() {
  const navigate = useNavigate();
  const [statusFilter, setStatusFilter] = useState<StatusFilter>("all");
  const [offset, setOffset] = useState(0);
  const workflows = useAsync(
    () =>
      listWorkflows({
        status: statusFilter === "all" ? undefined : [statusFilter],
        limit: PAGE_SIZE,
        offset,
      }),
    [statusFilter, offset],
  );
  const page = workflows.data;

  return (
    <>
      <PageHeader icon={WorkflowIcon} tone="brand" title="Workflows" description="Each workflow is one business request and everything done to fulfil it." />
      <div className="grid gap-6 xl:grid-cols-[minmax(0,2fr)_minmax(0,3fr)]">
        <div>
          <NewWorkflowCard onCreated={(id) => navigate(`/workflows/${id}`)} />
        </div>
        <Card>
          <CardHeader
            title="Your workflows"
            action={
              <SelectField
                label="Filter by status"
                srOnlyLabel
                value={statusFilter}
                options={STATUS_FILTERS}
                onChange={(v) => {
                  setStatusFilter(v);
                  setOffset(0);
                }}
                className="w-44"
              />
            }
          />
          {workflows.error && (
            <div className="p-4">
              <ErrorBanner message={workflows.error.message} onRetry={workflows.reload} />
            </div>
          )}
          {page && page.items.length === 0 ? (
            <EmptyState
              icon={<WorkflowIcon className="size-5" />}
              title={statusFilter === "all" ? "No workflows yet" : "No workflows with this status"}
              body="Use the New workflow form to describe a task and create your first workflow."
            />
          ) : (
            <ul className={cn("divide-y divide-line", workflows.loading && "opacity-60")}>
              {page?.items.map((wf, i) => (
                <motion.li key={wf.id} initial={{ opacity: 0, y: 14 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: Math.min(i, 12) * 0.04, duration: 0.4, ease: [0.2, 0.8, 0.2, 1] }}>
                  <Link to={`/workflows/${wf.id}`} className="row flex items-center gap-3 px-6 py-3.5">
                    <div className="min-w-0 flex-1">
                      <p className="truncate text-sm font-medium">{wf.title}</p>
                      <p className="mt-0.5 text-xs text-ink-muted">
                        {WORKFLOW_TYPE[wf.workflow_type]} · created {formatRelative(wf.created_at)}
                      </p>
                    </div>
                    <Badge tone={WORKFLOW_STATUS[wf.status].tone}>{WORKFLOW_STATUS[wf.status].label}</Badge>
                    <ChevronRight aria-hidden className="size-4 text-ink-muted" />
                  </Link>
                </motion.li>
              ))}
            </ul>
          )}
          {!page && workflows.loading && <p className="px-5 py-10 text-center text-sm text-ink-muted">Loading workflows…</p>}
          {page && <Pagination total={page.total} limit={page.limit} offset={page.offset} onChange={setOffset} />}
        </Card>
      </div>
    </>
  );
}
