import { ChevronRight, History } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router";

import { SelectField } from "../components/fields";
import { Badge, Card, CardHeader, EmptyState, ErrorBanner, PageHeader, Pagination, cn } from "../components/ui";
import { useAsync } from "../hooks/useAsync";
import { formatDateTime } from "../lib/format";
import { options, WORKFLOW_STATUS, WORKFLOW_TYPE } from "../lib/labels";
import { listWorkflows } from "../services/workflows";
import type { WorkflowStatus } from "../types/api";

const PAGE = 20;
const RAN: WorkflowStatus[] = ["running", "awaiting_approval", "completed", "failed", "cancelled"];

export default function HistoryPage() {
  const [status, setStatus] = useState<"ran" | WorkflowStatus>("ran");
  const [offset, setOffset] = useState(0);
  const list = useAsync(() => listWorkflows({ status: status === "ran" ? RAN : [status], limit: PAGE, offset }), [status, offset]);
  const page = list.data;
  return (
    <>
      <PageHeader icon={History} tone="cyan" title="Execution History" description="Every workflow that has been executed, with its outcome." />
      <Card>
        <CardHeader
          title="Runs"
          action={
            <SelectField
              label="Status"
              srOnlyLabel
              value={status}
              options={[{ value: "ran" as const, label: "All executed" }, ...options(WORKFLOW_STATUS)]}
              onChange={(v) => {
                setStatus(v);
                setOffset(0);
              }}
              className="w-44"
            />
          }
        />
        {list.error && <div className="p-4"><ErrorBanner message={list.error.message} onRetry={list.reload} /></div>}
        {page && page.items.length === 0 && <EmptyState icon={<History className="size-5" />} title="Nothing here yet" body="Executed workflows show up here." />}
        <ul className={cn("divide-y divide-line", list.loading && "opacity-60")}>
          {page?.items.map((w) => (
            <li key={w.id}>
              <Link to={`/workflows/${w.id}`} className="row flex items-center gap-3 px-6 py-3.5">
                <div className="min-w-0 flex-1">
                  <p className="truncate text-sm font-medium">{w.title}</p>
                  <p className="mt-0.5 text-xs text-ink-muted">{WORKFLOW_TYPE[w.workflow_type]} · {formatDateTime(w.created_at)}</p>
                </div>
                <Badge tone={WORKFLOW_STATUS[w.status].tone}>{WORKFLOW_STATUS[w.status].label}</Badge>
                <ChevronRight aria-hidden className="size-4 text-ink-muted" />
              </Link>
            </li>
          ))}
        </ul>
        {page && <Pagination total={page.total} limit={page.limit} offset={page.offset} onChange={setOffset} />}
      </Card>
    </>
  );
}
