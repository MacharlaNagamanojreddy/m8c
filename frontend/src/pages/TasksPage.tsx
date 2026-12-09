import { CheckSquare, Pencil, Plus, Search, Trash2 } from "lucide-react";
import { motion } from "motion/react";
import { useState } from "react";
import { Link } from "react-router";

import { ConfirmDialog } from "../components/Dialog";
import { SelectField } from "../components/fields";
import TaskFormDialog from "../components/TaskFormDialog";
import { Badge, Button, Card, EmptyState, ErrorBanner, PageHeader, Pagination, cn } from "../components/ui";
import { useAsync } from "../hooks/useAsync";
import { useCanWrite, READ_ONLY_HINT } from "../hooks/useCanWrite";
import { useDebounced } from "../hooks/useDebounced";
import { formatDate, isOverdue } from "../lib/format";
import { TASK_PRIORITY, TASK_STATUS } from "../lib/labels";
import { toApiError } from "../services/api";
import { createTask, deleteTask, listTasks, updateTask, type TaskInput } from "../services/tasks";
import type { Task, TaskSort, TaskStatus } from "../types/api";

const PAGE_SIZE = 20;

type StatusFilter = "open" | "all" | TaskStatus;
const STATUS_FILTERS: { value: StatusFilter; label: string }[] = [
  { value: "open", label: "Open" },
  { value: "all", label: "All statuses" },
  { value: "todo", label: "To do" },
  { value: "in_progress", label: "In progress" },
  { value: "done", label: "Done" },
  { value: "cancelled", label: "Cancelled" },
];
const SORTS: { value: TaskSort; label: string }[] = [
  { value: "-created_at", label: "Newest first" },
  { value: "priority", label: "Priority" },
  { value: "due_at", label: "Due soonest" },
  { value: "created_at", label: "Oldest first" },
];

function statusParam(filter: StatusFilter): TaskStatus[] | undefined {
  if (filter === "all") return undefined;
  if (filter === "open") return ["todo", "in_progress"];
  return [filter];
}

export default function TasksPage() {
  const canWrite = useCanWrite();
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState<StatusFilter>("open");
  const [sort, setSort] = useState<TaskSort>("-created_at");
  const [offset, setOffset] = useState(0);
  const q = useDebounced(search.trim(), 300);

  const tasks = useAsync(
    () => listTasks({ q: q || undefined, status: statusParam(statusFilter), sort, limit: PAGE_SIZE, offset }),
    [q, statusFilter, sort, offset],
  );

  const [editing, setEditing] = useState<Task | null>(null);
  const [formOpen, setFormOpen] = useState(false);
  const [deleting, setDeleting] = useState<Task | null>(null);
  const [busy, setBusy] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);

  const resetPage = <T,>(setter: (v: T) => void) => (v: T) => {
    setter(v);
    setOffset(0);
  };

  async function save(input: TaskInput) {
    if (editing) await updateTask(editing.id, input);
    else await createTask(input);
    setFormOpen(false);
    tasks.reload();
  }

  async function toggleDone(task: Task) {
    setActionError(null);
    try {
      await updateTask(task.id, { status: task.status === "done" ? "todo" : "done" });
      tasks.reload();
    } catch (err) {
      setActionError(toApiError(err).message);
    }
  }

  async function confirmDelete() {
    if (!deleting) return;
    setBusy(true);
    try {
      await deleteTask(deleting.id);
      setDeleting(null);
      tasks.reload();
    } catch (err) {
      setActionError(toApiError(err).message);
      setDeleting(null);
    } finally {
      setBusy(false);
    }
  }

  const page = tasks.data;
  const filtered = !!q || statusFilter !== "open";

  return (
    <>
      <PageHeader
        icon={CheckSquare}
        tone="cyan"
        title="Tasks"
        description="Your tasks, including those an approved workflow created."
        actions={
          <Button
            variant="primary"
            disabled={!canWrite}
            title={canWrite ? undefined : READ_ONLY_HINT}
            onClick={() => {
              setEditing(null);
              setFormOpen(true);
            }}
          >
            <Plus className="size-4" aria-hidden /> New task
          </Button>
        }
      />

      <Card>
        <div className="flex flex-wrap items-center gap-3 border-b border-line px-4 py-3">
          <div className="relative min-w-52 flex-1">
            <Search aria-hidden className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-ink-muted" />
            <input
              type="search"
              value={search}
              onChange={(e) => resetPage(setSearch)(e.target.value)}
              placeholder="Search tasks"
              aria-label="Search tasks"
              className="w-full rounded-xl border border-edge bg-field py-2.5 pl-9 pr-3 text-sm backdrop-blur-md transition focus:border-brand-400 focus:outline-none focus:ring-4 focus:ring-brand-500/25"
            />
          </div>
          <SelectField label="Status" srOnlyLabel value={statusFilter} options={STATUS_FILTERS} onChange={resetPage(setStatusFilter)} className="w-40" />
          <SelectField label="Sort by" srOnlyLabel value={sort} options={SORTS} onChange={resetPage(setSort)} className="w-40" />
        </div>

        {(tasks.error || actionError) && (
          <div className="p-4">
            <ErrorBanner message={actionError ?? tasks.error!.message} onRetry={tasks.error ? tasks.reload : undefined} />
          </div>
        )}

        {page && page.items.length === 0 ? (
          <EmptyState
            icon={<CheckSquare className="size-5" />}
            title={filtered ? "No matching tasks" : "No open tasks"}
            body={filtered ? "Try a different search or status." : "Create a task, or let a task-management workflow propose some for your approval."}
          />
        ) : (
          <ul className={cn("divide-y divide-line", tasks.loading && "opacity-60")} aria-busy={tasks.loading}>
            {page?.items.map((task, i) => {
              const done = task.status === "done";
              const overdue = isOverdue(task.due_at, done || task.status === "cancelled");
              return (
                <motion.li key={task.id} initial={{ opacity: 0, y: 14 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: Math.min(i, 12) * 0.04, duration: 0.4, ease: [0.2, 0.8, 0.2, 1] }} className="group row flex items-start gap-3 px-5 py-3.5">
                  <input
                    type="checkbox"
                    checked={done}
                    onChange={() => toggleDone(task)}
                    disabled={!canWrite}
                    aria-label={done ? `Mark "${task.title}" as not done` : `Mark "${task.title}" as done`}
                    className="mt-0.5 size-4 cursor-pointer rounded border-edge accent-brand-500"
                  />
                  <div className="min-w-0 flex-1">
                    <p className={cn("text-sm font-medium", done && "text-ink-muted line-through")}>{task.title}</p>
                    {task.description && <p className="mt-0.5 line-clamp-1 text-sm text-ink-muted">{task.description}</p>}
                    <div className="mt-1.5 flex flex-wrap items-center gap-2 text-xs text-ink-muted">
                      <Badge tone={TASK_PRIORITY[task.priority].tone}>{TASK_PRIORITY[task.priority].label}</Badge>
                      {task.status !== "todo" && !done && <Badge tone={TASK_STATUS[task.status].tone}>{TASK_STATUS[task.status].label}</Badge>}
                      {task.due_at && (
                        <span className={cn(overdue && "font-semibold text-danger")}>
                          {overdue ? "Overdue · " : "Due "}
                          {formatDate(task.due_at)}
                        </span>
                      )}
                      {task.workflow_id && (
                        <Link to={`/workflows/${task.workflow_id}`} className="text-link hover:underline">
                          From a workflow
                        </Link>
                      )}
                    </div>
                  </div>
                  <div className="flex shrink-0 gap-1 opacity-100 sm:opacity-0 sm:group-focus-within:opacity-100 sm:group-hover:opacity-100">
                    <Button
                      variant="ghost"
                      className="px-2"
                      disabled={!canWrite}
                      onClick={() => {
                        setEditing(task);
                        setFormOpen(true);
                      }}
                      aria-label={`Edit "${task.title}"`}
                    >
                      <Pencil className="size-4" />
                    </Button>
                    <Button variant="ghost" className="px-2 hover:text-danger" disabled={!canWrite} onClick={() => setDeleting(task)} aria-label={`Delete "${task.title}"`}>
                      <Trash2 className="size-4" />
                    </Button>
                  </div>
                </motion.li>
              );
            })}
          </ul>
        )}
        {!page && tasks.loading && <p className="px-4 py-10 text-center text-sm text-ink-muted">Loading tasks…</p>}
        {page && <Pagination total={page.total} limit={page.limit} offset={page.offset} onChange={setOffset} />}
      </Card>

      <TaskFormDialog open={formOpen} task={editing} onClose={() => setFormOpen(false)} onSubmit={save} />
      <ConfirmDialog
        open={!!deleting}
        title="Delete this task?"
        message={
          <>
            <span className="font-medium text-ink">{deleting?.title}</span> will be permanently deleted. This cannot be undone.
          </>
        }
        confirmLabel="Delete task"
        busy={busy}
        onConfirm={confirmDelete}
        onClose={() => setDeleting(null)}
      />
    </>
  );
}
