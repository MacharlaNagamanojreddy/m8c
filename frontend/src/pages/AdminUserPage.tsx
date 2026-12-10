import { ArrowLeft, UserRound } from "lucide-react";
import type { ReactNode } from "react";
import { Link, useParams } from "react-router";

import {
  Badge,
  Card,
  CardHeader,
  ErrorBanner,
  PageHeader,
  Skeleton,
} from "../components/ui";
import { useAsync } from "../hooks/useAsync";
import { formatDateTime } from "../lib/format";
import {
  TASK_PRIORITY,
  TASK_STATUS,
  WORKFLOW_STATUS,
  WORKFLOW_TYPE,
} from "../lib/labels";
import { getUserDetail } from "../services/admin";

function Section({
  title,
  total,
  shown,
  empty,
  children,
}: {
  title: string;
  total: number;
  shown: number;
  empty: string;
  children: ReactNode;
}) {
  return (
    <Card>
      <CardHeader
        title={`${title} (${total})`}
        description={total > shown ? `Showing the newest ${shown}.` : undefined}
      />
      {shown === 0 ? (
        <p className="px-5 py-4 text-sm text-ink-muted">{empty}</p>
      ) : (
        <ul className="divide-y divide-line">{children}</ul>
      )}
    </Card>
  );
}

export default function AdminUserPage() {
  const { userId = "" } = useParams();
  const detail = useAsync(() => getUserDetail(userId), [userId]);
  const data = detail.data;

  return (
    <>
      <p className="mb-4 text-sm">
        <Link
          to="/admin"
          className="inline-flex items-center gap-1.5 text-link hover:underline"
        >
          <ArrowLeft className="size-4" aria-hidden /> Back to Admin
        </Link>
      </p>
      <PageHeader
        icon={UserRound}
        tone="brand"
        title={data?.user.full_name ?? "Account"}
        description={
          data
            ? `${data.user.email} · read-only view, recorded in the audit log`
            : "Loading account"
        }
      />
      {detail.error && (
        <ErrorBanner message={detail.error.message} onRetry={detail.reload} />
      )}
      {detail.loading && !data && <Skeleton className="h-40" />}
      {data && (
        <div className="space-y-6">
          <div className="flex flex-wrap items-center gap-3 text-sm">
            <Badge tone="info">{data.user.role}</Badge>
            <Badge tone={data.user.is_active ? "success" : "danger"}>
              {data.user.is_active ? "Active" : "Deactivated"}
            </Badge>
            <span className="text-ink-muted">
              Joined {formatDateTime(data.user.created_at)}
            </span>
            <span className="text-ink-muted">
              Last sign-in{" "}
              {data.user.last_login_at
                ? formatDateTime(data.user.last_login_at)
                : "never"}
            </span>
            <span className="text-ink-muted">
              {data.pending_approvals} pending approvals
            </span>
          </div>

          <Section
            title="Workflows"
            total={data.workflow_count}
            shown={data.workflows.length}
            empty="No workflows."
          >
            {data.workflows.map((w) => (
              <li key={w.id} className="px-5 py-3 text-sm">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-medium">{w.title}</span>
                  <Badge tone={WORKFLOW_STATUS[w.status].tone}>
                    {WORKFLOW_STATUS[w.status].label}
                  </Badge>
                  <span className="text-xs text-ink-muted">
                    {WORKFLOW_TYPE[w.workflow_type]}
                  </span>
                  <span className="ml-auto text-xs text-ink-muted">
                    {formatDateTime(w.created_at)}
                  </span>
                </div>
                <p className="mt-1 text-xs text-ink-muted">{w.request}</p>
              </li>
            ))}
          </Section>

          <Section
            title="Tasks"
            total={data.task_count}
            shown={data.tasks.length}
            empty="No tasks."
          >
            {data.tasks.map((t) => (
              <li
                key={t.id}
                className="flex flex-wrap items-center gap-2 px-5 py-3 text-sm"
              >
                <span className="font-medium">{t.title}</span>
                <Badge tone={TASK_STATUS[t.status].tone}>
                  {TASK_STATUS[t.status].label}
                </Badge>
                <Badge tone={TASK_PRIORITY[t.priority].tone}>
                  {TASK_PRIORITY[t.priority].label}
                </Badge>
                {t.due_at && (
                  <span className="ml-auto text-xs text-ink-muted">
                    Due {formatDateTime(t.due_at)}
                  </span>
                )}
              </li>
            ))}
          </Section>

          <Section
            title="Recent activity"
            total={data.activity.length}
            shown={data.activity.length}
            empty="Nothing yet."
          >
            {data.activity.map((e) => (
              <li
                key={e.id}
                className="flex flex-wrap items-center gap-2 px-5 py-2.5 text-sm"
              >
                <span className="font-mono text-xs">{e.action}</span>
                <span className="ml-auto text-xs text-ink-muted">
                  {formatDateTime(e.created_at)}
                </span>
              </li>
            ))}
          </Section>
        </div>
      )}
    </>
  );
}
