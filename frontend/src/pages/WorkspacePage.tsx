import { Bot, Play, Send, Sparkles } from "lucide-react";
import { motion } from "motion/react";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { Link } from "react-router";

import PlanView from "../components/PlanView";
import StepResults from "../components/StepResults";
import { TiltCard } from "../components/motion";
import { Badge, Button, Card, CardHeader, ErrorBanner, PageHeader, Skeleton } from "../components/ui";
import { useAsync } from "../hooks/useAsync";
import { useCanWrite, READ_ONLY_HINT } from "../hooks/useCanWrite";
import { WORKFLOW_STATUS } from "../lib/labels";
import { toApiError } from "../services/api";
import { listTemplates, type WorkflowTemplate } from "../services/templates";
import { createWorkflow, executeWorkflow, getWorkflow, planWorkflow } from "../services/workflows";
import type { Workflow } from "../types/api";

type Phase = "compose" | "planning" | "review" | "running";

export default function WorkspacePage() {
  const canWrite = useCanWrite();
  const templates = useAsync(listTemplates);
  const [request, setRequest] = useState("");
  const [template, setTemplate] = useState<WorkflowTemplate | null>(null);
  const [phase, setPhase] = useState<Phase>("compose");
  const [workflow, setWorkflow] = useState<Workflow | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function plan(event: FormEvent) {
    event.preventDefault();
    if (request.trim().length < 3) return setError("Describe the task in a few words.");
    setError(null);
    setPhase("planning");
    let created: Workflow | null = null;
    try {
      created = await createWorkflow({ request, workflow_type: template?.workflow_type ?? "general" });
      setWorkflow(created);
      setWorkflow(await planWorkflow(created.id));
      setPhase("review");
    } catch (err) {
      setError(toApiError(err).message);
      setPhase(created ? "review" : "compose");
      if (created) setWorkflow(await getWorkflow(created.id).catch(() => created));
    }
  }

  async function run() {
    if (!workflow) return;
    setError(null);
    setPhase("running");
    try {
      setWorkflow(await executeWorkflow(workflow.id));
      setPhase("review");
    } catch (err) {
      setError(toApiError(err).message);
      setWorkflow(await getWorkflow(workflow.id).catch(() => workflow));
      setPhase("review");
    }
  }

  function reset() {
    setWorkflow(null);
    setPhase("compose");
    setRequest("");
    setTemplate(null);
    setError(null);
  }

  // The run request blocks until the workflow pauses or finishes, so poll for step progress.
  const runningId = useRef<string | null>(null);
  runningId.current = phase === "running" && workflow ? workflow.id : null;
  useEffect(() => {
    if (phase !== "running") return;
    const timer = setInterval(() => {
      const id = runningId.current;
      if (id) getWorkflow(id).then((fresh) => setWorkflow((cur) => (cur && cur.id === fresh.id && runningId.current ? fresh : cur))).catch(() => undefined);
    }, 2000);
    return () => clearInterval(timer);
  }, [phase]);

  const awaiting = workflow?.status === "awaiting_approval";

  return (
    <>
      <PageHeader icon={Bot} tone="violet" title="Agent Workspace" description="Describe a task, review the agent's plan, then run it. Sensitive steps wait for your approval." />
      {error && (
        <div className="mb-4">
          <ErrorBanner message={error} />
        </div>
      )}

      <div className="grid gap-6 xl:grid-cols-[minmax(0,2fr)_minmax(0,3fr)]">
        <div className="space-y-6">
          <Card>
            <CardHeader title="1 · Describe the task" description="Pick a template to start, or write your own." />
            <form onSubmit={plan} className="space-y-4 px-5 py-4">
              {templates.error && <ErrorBanner message={`Templates unavailable: ${templates.error.message}`} onRetry={templates.reload} />}
              <div className="grid gap-3 sm:grid-cols-2">
                {templates.loading && !templates.data && [0, 1, 2, 3].map((i) => <Skeleton key={i} className="h-24" />)}
                {templates.data?.map((t) => (
                  <TiltCard key={t.key} className={`rounded-2xl ${template?.key === t.key ? "glow-border" : ""}`}>
                    <button
                      type="button"
                      disabled={phase !== "compose"}
                      aria-pressed={template?.key === t.key}
                      onClick={() => {
                        setTemplate(t);
                        setRequest(t.request_hint);
                      }}
                      className="glass w-full rounded-2xl p-4 text-left disabled:opacity-60"
                    >
                      <p className="text-sm font-semibold">{t.title}</p>
                      <p className="mt-1 text-xs text-ink-muted">{t.description}</p>
                      {t.uses_approval && <Badge tone="warning">Needs approval</Badge>}
                    </button>
                  </TiltCard>
                ))}
              </div>
              <label className="block text-sm font-medium" htmlFor="ws-request">
                Request
              </label>
              <textarea
                id="ws-request"
                value={request}
                onChange={(e) => setRequest(e.target.value)}
                rows={4}
                maxLength={4000}
                disabled={phase !== "compose"}
                className="w-full rounded-2xl border border-edge bg-glass p-3 text-sm outline-none focus:border-brand-400"
                placeholder="e.g. Research competitors of Acme and write a one-page report"
              />
              <div className="flex gap-2">
                <Button type="submit" variant="primary" disabled={phase !== "compose" || !canWrite} title={canWrite ? undefined : READ_ONLY_HINT}>
                  <Sparkles className="size-4" aria-hidden /> {phase === "planning" ? "Planning…" : "Plan with agent"}
                </Button>
                {phase !== "compose" && phase !== "planning" && <Button type="button" onClick={reset}>New task</Button>}
              </div>
            </form>
          </Card>
        </div>

        <div className="space-y-6">
          <Card>
            <CardHeader
              title="2 · Review the plan"
              description="Nothing runs until you press Run."
              action={
                workflow ? (
                  <Badge tone={WORKFLOW_STATUS[workflow.status].tone} pulse={phase === "running" || awaiting}>
                    {WORKFLOW_STATUS[workflow.status].label}
                  </Badge>
                ) : undefined
              }
            />
            {phase === "planning" && (
              <div className="space-y-3 px-6 py-6" role="status">
                <p className="text-sm text-ink-muted">The planner agent is working. This can take up to a minute.</p>
                {[0, 1, 2].map((i) => <Skeleton key={i} className="h-14" />)}
              </div>
            )}
            {!workflow && phase === "compose" && <p className="px-6 py-10 text-center text-sm text-ink-muted">The plan will appear here.</p>}
            {workflow && workflow.steps.length > 0 && <PlanView plan={workflow.plan} steps={workflow.steps} />}
            {workflow && phase === "review" && workflow.status === "draft" && workflow.steps.length > 0 && (
              <div className="border-t border-line px-6 py-4">
                <Button variant="primary" onClick={run} disabled={!canWrite}>
                  <Play className="size-4" aria-hidden /> Run workflow
                </Button>
              </div>
            )}
          </Card>

          {workflow && phase !== "compose" && phase !== "planning" && workflow.status !== "draft" && (
            <motion.div initial={{ opacity: 0, y: 16 }} animate={{ opacity: 1, y: 0 }}>
              <Card>
                <CardHeader title="3 · Results" description="Exactly what each step produced." />
                {awaiting && (
                  <div className="flex items-center justify-between gap-3 border-b border-line bg-warning/8 px-6 py-3 text-sm">
                    <span>Paused: an action is waiting for your approval.</span>
                    <Link to="/approvals" className="btn-primary inline-flex items-center gap-1.5 rounded-xl px-3 py-1.5 text-sm">
                      <Send className="size-3.5" aria-hidden /> Open Approval Center
                    </Link>
                  </div>
                )}
                {workflow.error && <p className="px-6 py-3 text-sm text-danger">{workflow.error}</p>}
                <StepResults steps={workflow.steps} />
                <div className="border-t border-line px-6 py-3 text-xs">
                  <Link to={`/workflows/${workflow.id}`} className="text-brand-300 hover:underline">Open full details and timeline →</Link>
                </div>
              </Card>
            </motion.div>
          )}
        </div>
      </div>
    </>
  );
}
