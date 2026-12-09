import { Check, ExternalLink, ShieldCheck, X } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router";

import { ConfirmDialog } from "../components/Dialog";
import { Badge, Button, Card, CardHeader, EmptyState, ErrorBanner, PageHeader, Skeleton } from "../components/ui";
import { useAsync } from "../hooks/useAsync";
import { useCanWrite, READ_ONLY_HINT } from "../hooks/useCanWrite";
import { formatDateTime } from "../lib/format";
import { toApiError } from "../services/api";
import { decideApproval, listApprovals, resumeApproval, type Approval } from "../services/approvals";

export default function ApprovalsPage() {
  const canWrite = useCanWrite();
  const data = useAsync(listApprovals, []);
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [outcome, setOutcome] = useState<{ ok: boolean; text: string } | null>(null);
  const [confirming, setConfirming] = useState<Approval | null>(null);

  async function decide(id: string, decision: "approve" | "reject") {
    setBusy(id); setError(null); setOutcome(null);
    try {
      await decideApproval(id, decision);
      if (decision === "approve") {
        const wf = await resumeApproval(id);
        setOutcome(wf.status === "failed"
          ? { ok: false, text: `Approved, but the action did not complete: ${wf.error ?? "it failed"}` }
          : { ok: true, text: `Approved and executed. Workflow is ${wf.status.replace("_", " ")}.` });
      } else setOutcome({ ok: true, text: "Rejected. Nothing was executed." });
      data.reload();
    } catch (err) { setError(toApiError(err).message); }
    finally { setBusy(null); setConfirming(null); }
  }

  return <>
    <PageHeader icon={ShieldCheck} tone="violet" title="Approval Center" description="Review proposed sensitive actions. Approved actions execute once, then their workflow resumes." />
    {error && <div className="mb-5"><ErrorBanner message={error} /></div>}
    {outcome && <div role="status" className={`mb-5 rounded-2xl border px-4 py-3 text-sm ${outcome.ok ? "border-success/30 bg-success/10" : "border-danger/30 bg-danger/10"}`}>{outcome.text}</div>}
    {data.error && <ErrorBanner message={data.error.message} onRetry={data.reload} />}
    {data.loading && !data.data && <div className="space-y-4">{[0, 1].map((i) => <Skeleton key={i} className="h-40" />)}</div>}
    {data.data?.length === 0 && <Card><EmptyState icon={<Check className="size-6" />} title="No pending approvals" body="When an agent proposes a sensitive action, it will appear here for your decision." /></Card>}
    <div className="space-y-4">{data.data?.map((item) => <Card key={item.id}>
      <CardHeader title={item.title} description={`${item.action} · requested ${formatDateTime(item.created_at)}`} action={<Badge tone="warning" pulse>Pending</Badge>} />
      <div className="space-y-4 p-6">
        <p className="text-sm text-ink-muted">{item.reason}</p>
        <pre className="overflow-auto rounded-xl bg-glass-hi p-4 text-xs text-ink-muted">{JSON.stringify(item.payload.arguments ?? item.payload, null, 2)}</pre>
        {item.expires_at && <p className="text-xs text-ink-muted">Expires {formatDateTime(item.expires_at)}</p>}
        <div className="flex flex-wrap items-center gap-2">
          <Button variant="primary" disabled={busy === item.id || !canWrite} title={canWrite ? undefined : READ_ONLY_HINT} onClick={() => setConfirming(item)}><Check className="size-4" />Approve and resume</Button>
          <Button variant="danger" disabled={busy === item.id || !canWrite} title={canWrite ? undefined : READ_ONLY_HINT} onClick={() => decide(item.id, "reject")}><X className="size-4" />Reject</Button>
          <Link className="ml-auto inline-flex items-center gap-1 text-sm text-ink-muted hover:text-ink" to={`/workflows/${item.workflow_id}`}>View workflow <ExternalLink className="size-3" /></Link>
        </div>
      </div>
    </Card>)}</div>
    <ConfirmDialog open={confirming !== null} title="Approve this action?" message={confirming ? `${confirming.title}. This will run once and cannot be undone.` : ""} confirmLabel="Approve and run" busy={busy !== null} onConfirm={() => confirming && decide(confirming.id, "approve")} onClose={() => setConfirming(null)} />
  </>;
}
