import { ArrowLeft, ListChecks, ScrollText, Sparkles, Workflow as WorkflowIcon } from "lucide-react";
import { motion } from "motion/react";
import { useState } from "react";
import { Link, useParams } from "react-router";

import { ConfirmDialog } from "../components/Dialog";
import PlanView from "../components/PlanView";
import StepResults from "../components/StepResults";
import { Badge, Button, Card, CardHeader, EmptyState, ErrorBanner, PageHeader, Skeleton } from "../components/ui";
import { useAsync } from "../hooks/useAsync";
import { useCanWrite } from "../hooks/useCanWrite";
import { formatDateTime } from "../lib/format";
import { WORKFLOW_STATUS, WORKFLOW_TYPE } from "../lib/labels";
import { toApiError } from "../services/api";
import { cancelWorkflow, executeWorkflow, getWorkflow, listWorkflowEvents, planWorkflow, recoverWorkflow } from "../services/workflows";
import type { WorkflowStatus } from "../types/api";
import NotFoundPage from "./NotFoundPage";

const TERMINAL: WorkflowStatus[] = ["completed", "failed", "cancelled"];

export default function WorkflowDetailPage() {
  const canWrite = useCanWrite();
  const { workflowId = "" } = useParams();
  const workflow = useAsync(() => getWorkflow(workflowId), [workflowId]);
  const events = useAsync(() => listWorkflowEvents(workflowId), [workflowId]);
  const [confirming, setConfirming] = useState(false);
  const [cancelling, setCancelling] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);
  const [planning, setPlanning] = useState(false);
  const [executing, setExecuting] = useState(false);

  if (workflow.error?.status === 404 || workflow.error?.code === "validation_error") return <NotFoundPage />;

  const wf = workflow.data;

  async function cancel() {
    setCancelling(true);
    setActionError(null);
    try {
      workflow.setData(await cancelWorkflow(workflowId));
      events.reload();
    } catch (err) {
      setActionError(toApiError(err).message);
    } finally {
      setCancelling(false);
      setConfirming(false);
    }
  }

  async function generatePlan() {
    setPlanning(true);
    setActionError(null);
    try {
      workflow.setData(await planWorkflow(workflowId));
    } catch (err) {
      setActionError(toApiError(err).message);
    } finally {
      // The server records the attempt (and any failure) on the timeline either way.
      events.reload();
      setPlanning(false);
    }
  }

  async function execute() {
    setExecuting(true);
    setActionError(null);
    try {
      workflow.setData(await executeWorkflow(workflowId));
    } catch (err) {
      setActionError(toApiError(err).message);
    } finally {
      events.reload();
      setExecuting(false);
    }
  }

  async function recover() {
    setExecuting(true);
    setActionError(null);
    try {
      workflow.setData(await recoverWorkflow(workflowId));
    } catch (err) {
      setActionError(toApiError(err).message);
    } finally {
      events.reload();
      setExecuting(false);
    }
  }

  return (
    <>
      <Link to="/workflows" className="mb-5 inline-flex items-center gap-1.5 text-sm text-ink-muted transition hover:-translate-x-0.5 hover:text-ink">
        <ArrowLeft className="size-4" aria-hidden /> All workflows
      </Link>

      {workflow.error && <ErrorBanner message={workflow.error.message} onRetry={workflow.reload} />}
      {!wf && workflow.loading && (
        <div className="space-y-4">
          <Skeleton className="h-12 w-2/3" />
          <Skeleton className="h-40" />
        </div>
      )}

      {wf && (
        <>
          <PageHeader
            icon={WorkflowIcon}
            tone="brand"
            title={wf.title}
            description={`${WORKFLOW_TYPE[wf.workflow_type]} · created ${formatDateTime(wf.created_at)}`}
            actions={
              <>
                <Badge tone={WORKFLOW_STATUS[wf.status].tone} pulse={wf.status === "running" || wf.status === "awaiting_approval"}>
                  {WORKFLOW_STATUS[wf.status].label}
                </Badge>
                {!TERMINAL.includes(wf.status) && <Button onClick={() => setConfirming(true)} disabled={!canWrite}>Cancel workflow</Button>}
                {wf.status === "draft" && wf.plan && <Button variant="primary" onClick={execute} disabled={executing || !canWrite}>{executing ? "Executing…" : "Execute plan"}</Button>}
                {wf.status === "running" && <Button variant="primary" onClick={recover} disabled={executing || !canWrite}>{executing ? "Resuming…" : "Resume workflow"}</Button>}
              </>
            }
          />
          {actionError && (
            <div className="mb-4">
              <ErrorBanner message={actionError} />
            </div>
          )}

          <div className="grid gap-6 lg:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
            <div className="space-y-6">
              <Card>
                <CardHeader title="Request" />
                <p className="whitespace-pre-wrap px-6 py-5 text-sm leading-relaxed">{wf.request}</p>
              </Card>

              <Card>
                <CardHeader
                  title="Execution plan"
                  description="Steps the agents plan and run, in order."
                  action={
                    wf.status === "draft" ? (
                      <Button variant="primary" onClick={generatePlan} disabled={planning || !canWrite}>
                        <Sparkles className="size-4" aria-hidden />
                        {planning ? "Planning…" : wf.steps.length ? "Re-plan" : "Generate plan"}
                      </Button>
                    ) : undefined
                  }
                />
                {planning ? (
                  <div className="space-y-3 px-6 py-6" role="status" aria-live="polite">
                    <p className="text-sm text-ink-muted">The planner agent is working on a plan. This can take up to a minute.</p>
                    {[0, 1, 2].map((i) => (
                      <Skeleton key={i} className="h-14" />
                    ))}
                  </div>
                ) : wf.steps.length === 0 ? (
                  <EmptyState
                    icon={<ListChecks className="size-6" />}
                    title="No plan yet"
                    body={wf.status === "cancelled" ? "This workflow was cancelled before it was planned." : "Generate a plan and the planner agent breaks this request into steps for you to review. Nothing runs yet."}
                  />
                ) : (
                  <PlanView plan={wf.plan} steps={wf.steps} />
                )}
              </Card>
            </div>

            <div className="space-y-6">
            {wf.steps.some((s) => s.output) && (
              <Card>
                <CardHeader title="Results" description="What each step produced." />
                <StepResults steps={wf.steps} />
              </Card>
            )}
            <Card>
              <CardHeader title="Timeline" description="Every event, oldest first." />
              {events.error && (
                <div className="p-4">
                  <ErrorBanner message={events.error.message} onRetry={events.reload} />
                </div>
              )}
              {events.data && events.data.length === 0 && <EmptyState icon={<ScrollText className="size-6" />} title="No events yet" body="Events appear here as the workflow progresses." />}
              <ol className="relative px-6 py-5">
                {events.data?.map((event, i, all) => {
                  const last = i === all.length - 1;
                  return (
                    <motion.li
                      key={event.id}
                      initial={{ opacity: 0, x: -14 }}
                      animate={{ opacity: 1, x: 0 }}
                      transition={{ delay: i * 0.08, duration: 0.45, ease: [0.2, 0.8, 0.2, 1] }}
                      className="relative flex gap-4 pb-6 last:pb-0"
                    >
                      {!last && <span aria-hidden className="absolute left-[7px] top-4 h-full w-px bg-gradient-to-b from-brand-400/70 to-transparent" />}
                      <span className="relative mt-1.5 grid size-4 shrink-0 place-items-center">
                        {last && <span aria-hidden className="absolute inset-0 animate-ping-slow rounded-full bg-brand-400/60" />}
                        <span aria-hidden className="relative size-3 rounded-full bg-gradient-to-br from-cyan-300 to-brand-500 shadow-[0_0_12px_rgb(79_124_255)]" />
                      </span>
                      <div>
                        <p className="text-sm">{event.message}</p>
                        <p className="text-xs text-ink-muted">
                          <time dateTime={event.created_at}>{formatDateTime(event.created_at)}</time> · {event.event_type}
                        </p>
                      </div>
                    </motion.li>
                  );
                })}
              </ol>
            </Card>
            </div>
          </div>
        </>
      )}

      <ConfirmDialog
        open={confirming}
        title="Cancel this workflow?"
        message="It will stop and cannot be resumed. Records and the timeline are kept."
        confirmLabel="Cancel workflow"
        busy={cancelling}
        onConfirm={cancel}
        onClose={() => setConfirming(false)}
      />
    </>
  );
}
