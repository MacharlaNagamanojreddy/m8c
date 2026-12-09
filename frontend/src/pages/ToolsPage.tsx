import { ChevronDown, Database, FileText, Globe, Lock, Send, ShieldAlert, Wrench, type LucideIcon } from "lucide-react";
import { motion } from "motion/react";
import { useMemo, useState } from "react";

import { Stagger, StaggerItem, TiltCard } from "../components/motion";
import { Badge, Card, EmptyState, ErrorBanner, GlassIcon, PageHeader, Skeleton, cn } from "../components/ui";
import { useAsync } from "../hooks/useAsync";
import { WORKFLOW_TYPE } from "../lib/labels";
import { describeSchema } from "../lib/schema";
import { listTools } from "../services/tools";
import type { ToolInfo, ToolSideEffect, WorkflowType } from "../types/api";

const SIDE_EFFECT: Record<ToolSideEffect, { label: string; icon: LucideIcon; hint: string }> = {
  none: { label: "No side effects", icon: FileText, hint: "Reads or prepares content only." },
  internal_write: { label: "Changes your data", icon: Database, hint: "Writes to records in this platform." },
  external_read: { label: "Reads the web", icon: Globe, hint: "Fetches information from outside." },
  external_write: { label: "Acts externally", icon: Send, hint: "Affects the outside world; cannot be undone." },
};

type Filter = "all" | "approval" | "unavailable";

function SchemaTable({ tool }: { tool: ToolInfo }) {
  const rows = describeSchema(tool.input_schema);
  return (
    <div className="overflow-x-auto rounded-2xl border border-line bg-field">
      <table className="w-full text-left text-xs">
        <caption className="sr-only">Arguments for {tool.name}</caption>
        <thead className="text-ink-muted">
          <tr>
            <th className="px-3 py-2 font-medium">Argument</th>
            <th className="px-3 py-2 font-medium">Type</th>
            <th className="px-3 py-2 font-medium">Rules</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-line">
          {rows.map((row) => (
            <tr key={row.name}>
              <td className="whitespace-nowrap px-3 py-2 font-mono text-[12px]">
                {row.name}
                {row.required && (
                  <span className="ml-1 text-danger" title="Required" aria-label="required">
                    *
                  </span>
                )}
              </td>
              <td className="px-3 py-2 font-mono text-[12px] text-link">{row.type}</td>
              <td className="px-3 py-2 text-ink-muted">{row.notes.join(" · ") || "—"}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function ToolCard({ tool }: { tool: ToolInfo }) {
  const effect = SIDE_EFFECT[tool.side_effect];
  return (
    <StaggerItem as="li" className="h-full">
      <TiltCard className={cn("glass flex h-full flex-col rounded-3xl p-6", !tool.available && "opacity-80")}>
        <div className="flex items-start gap-3.5">
          <GlassIcon icon={effect.icon} tone={tool.requires_approval ? "amber" : "brand"} />
          <div className="min-w-0 flex-1">
            <h3 className="truncate font-mono text-[15px] font-semibold">{tool.name}</h3>
            <p className="text-xs text-ink-muted">{effect.label}</p>
          </div>
          {tool.available ? <Badge tone="success" pulse>Available</Badge> : <Badge tone="danger">Unavailable</Badge>}
        </div>

        <p className="mt-4 text-sm leading-relaxed">{tool.description}</p>

        {!tool.available && tool.unavailable_reason && (
          <p className="mt-3 flex items-start gap-2 rounded-2xl border border-danger/30 bg-danger/10 px-3 py-2 text-xs text-danger">
            <ShieldAlert className="mt-0.5 size-3.5 shrink-0" aria-hidden />
            {tool.unavailable_reason}
          </p>
        )}

        <div className="mt-3 rounded-2xl border border-line bg-field px-3.5 py-3 text-xs">
          {tool.requires_approval ? (
            <p className="flex items-start gap-2 text-warning">
              <Lock className="mt-0.5 size-3.5 shrink-0" aria-hidden />
              <span>
                <span className="font-semibold">Needs your approval.</span> <span className="text-ink-muted">{tool.approval_reason}</span>
              </span>
            </p>
          ) : (
            <p className="text-ink-muted">Runs without approval. {effect.hint}</p>
          )}
        </div>

        <dl className="mt-4 flex flex-wrap items-center gap-x-4 gap-y-2 text-xs text-ink-muted">
          <div className="flex items-center gap-1.5">
            <dt>Permission</dt>
            <dd className="rounded-md border border-line bg-glass px-1.5 py-0.5 font-mono text-[11px] text-ink">{tool.permission}</dd>
          </div>
          <div className="flex flex-wrap items-center gap-1.5">
            <dt>Used in</dt>
            <dd className="flex flex-wrap gap-1">
              {tool.workflow_types.map((t) => (
                <span key={t} className="rounded-full border border-info/25 bg-info/10 px-2 py-0.5 text-[11px] text-info">
                  {WORKFLOW_TYPE[t as WorkflowType] ?? t}
                </span>
              ))}
            </dd>
          </div>
        </dl>

        <details className="group mt-auto pt-4">
          <summary className="flex cursor-pointer list-none items-center gap-1.5 text-xs font-semibold text-link hover:underline [&::-webkit-details-marker]:hidden">
            <ChevronDown className="size-3.5 transition-transform group-open:rotate-180" aria-hidden />
            Input schema
          </summary>
          <div className="mt-2.5">
            <SchemaTable tool={tool} />
          </div>
        </details>
      </TiltCard>
    </StaggerItem>
  );
}

export default function ToolsPage() {
  const tools = useAsync(listTools);
  const [filter, setFilter] = useState<Filter>("all");

  const all = tools.data ?? [];
  const counts = useMemo(
    () => ({
      all: all.length,
      approval: all.filter((t) => t.requires_approval).length,
      unavailable: all.filter((t) => !t.available).length,
    }),
    [all],
  );
  const shown = all.filter((t) => (filter === "approval" ? t.requires_approval : filter === "unavailable" ? !t.available : true));

  const FILTERS: { id: Filter; label: string }[] = [
    { id: "all", label: "All tools" },
    { id: "approval", label: "Need approval" },
    { id: "unavailable", label: "Unavailable" },
  ];

  return (
    <>
      <PageHeader
        icon={Wrench}
        tone="amber"
        title="Tools"
        description="Everything an agent is allowed to do. The model can only ask for these by name; the platform decides whether each call runs, needs your approval, or is refused."
      />

      <div role="tablist" aria-label="Filter tools" className="glass relative mb-7 inline-flex rounded-2xl p-1">
        {FILTERS.map((f) => (
          <button
            key={f.id}
            role="tab"
            type="button"
            aria-selected={filter === f.id}
            onClick={() => setFilter(f.id)}
            className={cn("relative rounded-xl px-4 py-2 text-sm font-medium transition-colors", filter === f.id ? "text-ink" : "text-ink-muted hover:text-ink")}
          >
            {filter === f.id && (
              <motion.span
                layoutId="tools-filter"
                transition={{ type: "spring", stiffness: 420, damping: 34 }}
                className="absolute inset-0 rounded-xl border border-edge bg-gradient-to-r from-brand-500/30 to-indigo-500/15 shadow-[0_8px_20px_-8px_rgb(79_124_255/0.8)]"
              />
            )}
            <span className="relative">
              {f.label} <span className="ml-1 text-xs opacity-70">{counts[f.id]}</span>
            </span>
          </button>
        ))}
      </div>

      {tools.error && <ErrorBanner message={tools.error.message} onRetry={tools.reload} />}
      {!tools.data && tools.loading && (
        <div className="grid gap-5 md:grid-cols-2">
          {[0, 1, 2, 3].map((i) => (
            <Skeleton key={i} className="h-64" />
          ))}
        </div>
      )}

      {tools.data && shown.length === 0 ? (
        <Card>
          <EmptyState icon={<Wrench className="size-5" />} title="Nothing here" body="No tools match this filter." />
        </Card>
      ) : (
        tools.data && (
          <Stagger as="ul" key={filter} className="grid items-stretch gap-5 md:grid-cols-2">
            {shown.map((tool) => (
              <ToolCard key={tool.name} tool={tool} />
            ))}
          </Stagger>
        )
      )}
    </>
  );
}
