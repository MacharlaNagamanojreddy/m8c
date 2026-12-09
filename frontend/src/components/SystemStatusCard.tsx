import { RefreshCw } from "lucide-react";

import { useAsync } from "../hooks/useAsync";
import { getLiveness, getReadiness } from "../services/health";
import type { ComponentHealth, ReadinessResponse } from "../types/api";
import { Badge, Button, Card, CardHeader } from "./ui";

const OVERALL: Record<ReadinessResponse["status"], { tone: "success" | "warning" | "danger"; label: string }> = {
  ready: { tone: "success", label: "All systems ready" },
  degraded: { tone: "warning", label: "Degraded" },
  not_ready: { tone: "danger", label: "Not ready" },
};

function componentBadge(c: ComponentHealth) {
  if (c.status === "ok") return <Badge tone="success">Operational</Badge>;
  if (c.status === "not_configured") return <Badge tone="neutral">Not configured</Badge>;
  return <Badge tone={c.required ? "danger" : "warning"}>Unavailable</Badge>;
}

const LABELS: Record<string, string> = { database: "PostgreSQL", redis: "Redis" };

/** Live backend status from /health and /health/ready. Shows real failures, never a guess. */
export default function SystemStatusCard() {
  const readiness = useAsync(getReadiness);
  const liveness = useAsync(getLiveness);
  const reload = () => {
    readiness.reload();
    liveness.reload();
  };

  return (
    <Card>
      <CardHeader
        title="System status"
        description={liveness.data ? `API v${liveness.data.version} · ${liveness.data.environment}` : "Backend health checks"}
        action={
          <Button onClick={reload} disabled={readiness.loading} aria-label="Refresh system status">
            <RefreshCw className={readiness.loading ? "size-4 animate-spin" : "size-4"} aria-hidden />
            Refresh
          </Button>
        }
      />
      <div className="px-5 py-4" aria-live="polite">
        {readiness.error && !readiness.data ? (
          <div className="flex items-center justify-between gap-4">
            <div>
              <p className="text-sm font-semibold text-ink">API unreachable</p>
              <p className="text-sm text-ink-muted">{readiness.error.message}</p>
            </div>
            <Badge tone="danger">Offline</Badge>
          </div>
        ) : readiness.data ? (
          <>
            <div className="mb-3 flex items-center justify-between">
              <p className="text-sm font-medium text-ink">API</p>
              <Badge tone={OVERALL[readiness.data.status].tone}>{OVERALL[readiness.data.status].label}</Badge>
            </div>
            <ul className="divide-y divide-line">
              {Object.entries(readiness.data.components).map(([name, c]) => (
                <li key={name} className="flex items-center justify-between py-2.5">
                  <div>
                    <p className="text-sm text-ink">{LABELS[name] ?? name}</p>
                    <p className="text-xs text-ink-muted">
                      {c.required ? "Required" : "Optional"}
                      {c.latency_ms != null && ` · ${c.latency_ms} ms`}
                      {c.detail && ` · ${c.detail}`}
                    </p>
                  </div>
                  {componentBadge(c)}
                </li>
              ))}
            </ul>
          </>
        ) : (
          <p className="text-sm text-ink-muted">Checking…</p>
        )}
      </div>
    </Card>
  );
}
