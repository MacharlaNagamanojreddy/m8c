import { useAsync } from "./useAsync";
import { listApprovals } from "../services/approvals";
import { listTasks } from "../services/tasks";
import { listTools } from "../services/tools";
import type { WorkflowSummary } from "../types/api";
import { listWorkflows } from "../services/workflows";

export interface DashboardStats {
  workflows: number | null;
  drafts: number | null;
  pendingApprovals: number | null;
  completed: number | null;
  recent: WorkflowSummary[];
  openTasks: number | null;
  toolsReady: number | null;
  toolsTotal: number | null;
}

/** Real counts from the API. A failed request yields null for that tile, never a made-up number. */
export function useDashboardStats() {
  return useAsync<DashboardStats>(async () => {
    const [all, drafts, open, tools, approvals, completed] = await Promise.allSettled([
      listWorkflows({ limit: 5 }),
      listWorkflows({ status: ["draft"], limit: 1 }),
      listTasks({ status: ["todo", "in_progress"], limit: 1 }),
      listTools(),
      listApprovals(),
      listWorkflows({ status: ["completed"], limit: 1 }),
    ]);
    const ok = <T,>(r: PromiseSettledResult<T>) => (r.status === "fulfilled" ? r.value : null);
    const toolList = ok(tools);
    return {
      workflows: ok(all)?.total ?? null,
      recent: ok(all)?.items ?? [],
      pendingApprovals: ok(approvals)?.length ?? null,
      completed: ok(completed)?.total ?? null,
      drafts: ok(drafts)?.total ?? null,
      openTasks: ok(open)?.total ?? null,
      toolsReady: toolList ? toolList.filter((t) => t.available).length : null,
      toolsTotal: toolList ? toolList.length : null,
    };
  });
}
