import { Search, UserCog } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router";

import { SelectField } from "../components/fields";
import {
  Badge,
  Button,
  Card,
  CardHeader,
  EmptyState,
  ErrorBanner,
  PageHeader,
  Pagination,
  Skeleton,
  cn,
} from "../components/ui";
import { useAsync } from "../hooks/useAsync";
import { useAuth } from "../hooks/useAuth";
import { useDebounced } from "../hooks/useDebounced";
import { formatDateTime } from "../lib/format";
import { toApiError } from "../services/api";
import {
  countRoles,
  listAuditLog,
  listToolSwitches,
  listUsers,
  setToolSwitch,
  updateUser,
} from "../services/admin";
import type { User, UserRole } from "../types/api";

const PAGE_SIZE = 20;
const ROLES: { value: UserRole; label: string }[] = [
  { value: "user", label: "User" },
  { value: "viewer", label: "Viewer (read-only)" },
  { value: "admin", label: "Admin" },
];
const ROLE_TONE = {
  admin: "info",
  user: "neutral",
  viewer: "warning",
} as const;

const ROLE_INFO: { role: UserRole; title: string; can: string[] }[] = [
  {
    role: "admin",
    title: "Admin",
    can: [
      "Everything a user can",
      "See every account and its data (read-only)",
      "Change roles, deactivate, switch tools",
      "Read the audit log",
    ],
  },
  {
    role: "user",
    title: "User",
    can: [
      "Create and run workflows",
      "Approve or reject own actions",
      "Manage own tasks",
      "Sees only own data",
    ],
  },
  {
    role: "viewer",
    title: "Viewer",
    can: [
      "Read own tasks and workflows",
      "Cannot create, run or approve",
      "Cannot change anything",
    ],
  },
];

function RolesSection({
  selected,
  onSelect,
  version,
}: {
  selected: UserRole | null;
  onSelect: (role: UserRole | null) => void;
  version: number;
}) {
  const counts = useAsync(countRoles, [version]);
  const countOf = (role: UserRole) =>
    counts.data?.find((c) => c.role === role)?.count;
  return (
    <section aria-label="Roles">
      {counts.error && (
        <ErrorBanner message={counts.error.message} onRetry={counts.reload} />
      )}
      <div className="grid gap-4 md:grid-cols-3">
        {ROLE_INFO.map(({ role, title, can }) => (
          <button
            key={role}
            type="button"
            aria-pressed={selected === role}
            aria-label={`Show ${title} accounts`}
            onClick={() => onSelect(selected === role ? null : role)}
            className={cn(
              "glass rounded-3xl p-5 text-left transition hover:-translate-y-0.5",
              selected === role && "ring-2 ring-brand-400",
            )}
          >
            <span className="flex items-center justify-between">
              <Badge tone={ROLE_TONE[role]}>{title}</Badge>
              <span className="text-2xl font-semibold">
                {countOf(role) ?? "–"}
              </span>
            </span>
            <ul className="mt-3 space-y-1 text-xs text-ink-muted">
              {can.map((line) => (
                <li key={line}>{line}</li>
              ))}
            </ul>
          </button>
        ))}
      </div>
    </section>
  );
}

function UsersCard({
  role,
  onChanged,
}: {
  role: UserRole | null;
  onChanged: () => void;
}) {
  const { user: me } = useAuth();
  const [search, setSearch] = useState("");
  const [offset, setOffset] = useState(0);
  const q = useDebounced(search.trim(), 300);
  const users = useAsync(
    () =>
      listUsers({
        q: q || undefined,
        role: role ?? undefined,
        limit: PAGE_SIZE,
        offset,
      }),
    [q, role, offset],
  );
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);

  async function change(
    target: User,
    patch: { role?: UserRole; is_active?: boolean },
  ) {
    setBusy(target.id);
    setError(null);
    try {
      await updateUser(target.id, patch);
      users.reload();
      onChanged();
    } catch (err) {
      setError(toApiError(err).message);
    } finally {
      setBusy(null);
    }
  }

  const page = users.data;
  return (
    <Card>
      <CardHeader
        title="Accounts"
        description="Change what an account may do. Changes apply on its next request and are written to the audit log."
      />
      <div className="border-b border-line px-4 py-3">
        <div className="relative">
          <Search
            aria-hidden
            className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-ink-muted"
          />
          <input
            type="search"
            value={search}
            onChange={(e) => {
              setSearch(e.target.value);
              setOffset(0);
            }}
            placeholder="Search by name or email"
            aria-label="Search accounts"
            className="w-full rounded-xl border border-edge bg-field py-2.5 pl-9 pr-3 text-sm backdrop-blur-md focus:border-brand-400 focus:outline-none focus:ring-4 focus:ring-brand-500/25"
          />
        </div>
      </div>
      {(users.error || error) && (
        <div className="p-4">
          <ErrorBanner
            message={error ?? users.error!.message}
            onRetry={users.error ? users.reload : undefined}
          />
        </div>
      )}
      {users.loading && !page && (
        <div className="p-6">
          <Skeleton className="h-24" />
        </div>
      )}
      {page && page.items.length === 0 && (
        <EmptyState
          icon={<UserCog className="size-5" />}
          title="No matching accounts"
          body="Try a different search."
        />
      )}
      <ul className={cn("divide-y divide-line", users.loading && "opacity-60")}>
        {page?.items.map((u) => {
          const self = u.id === me?.id;
          return (
            <li
              key={u.id}
              className="flex flex-wrap items-center gap-3 px-5 py-3.5 text-sm"
            >
              <div className="min-w-0 flex-1">
                <p className="truncate font-medium">
                  {u.full_name}{" "}
                  {self && (
                    <span className="text-xs text-ink-muted">(you)</span>
                  )}
                </p>
                <p className="truncate text-xs text-ink-muted">
                  {u.email} · last sign-in{" "}
                  {u.last_login_at ? formatDateTime(u.last_login_at) : "never"}
                </p>
              </div>
              {!u.is_active && <Badge tone="danger">Deactivated</Badge>}
              <Badge tone={ROLE_TONE[u.role]}>{u.role}</Badge>
              <Link
                to={`/admin/users/${u.id}`}
                className="btn-glass rounded-xl px-4 py-2 text-sm font-medium text-ink"
                aria-label={`View ${u.email}`}
              >
                View
              </Link>
              <SelectField
                label={`Role for ${u.email}`}
                srOnlyLabel
                value={u.role}
                options={ROLES}
                disabled={self || busy === u.id}
                onChange={(role) => change(u, { role })}
                className="w-44"
              />
              <Button
                variant={u.is_active ? "danger" : "secondary"}
                disabled={self || busy === u.id}
                onClick={() => change(u, { is_active: !u.is_active })}
                aria-label={`${u.is_active ? "Deactivate" : "Reactivate"} ${u.email}`}
              >
                {u.is_active ? "Deactivate" : "Reactivate"}
              </Button>
            </li>
          );
        })}
      </ul>
      {page && (
        <Pagination
          total={page.total}
          limit={PAGE_SIZE}
          offset={offset}
          onChange={setOffset}
        />
      )}
    </Card>
  );
}

function ToolsCard({ onChanged }: { onChanged: () => void }) {
  const tools = useAsync(listToolSwitches);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);

  async function toggle(name: string, enabled: boolean) {
    setBusy(name);
    setError(null);
    try {
      await setToolSwitch(name, enabled);
      tools.reload();
      onChanged();
    } catch (err) {
      setError(toApiError(err).message);
    } finally {
      setBusy(null);
    }
  }

  return (
    <Card>
      <CardHeader
        title="Tools"
        description="Switch a tool off for everyone. It takes effect at once, including for steps already planned or approved."
      />
      {(tools.error || error) && (
        <div className="p-4">
          <ErrorBanner
            message={error ?? tools.error!.message}
            onRetry={tools.error ? tools.reload : undefined}
          />
        </div>
      )}
      {tools.loading && !tools.data && (
        <div className="p-6">
          <Skeleton className="h-24" />
        </div>
      )}
      <ul className="divide-y divide-line">
        {tools.data?.map((t) => (
          <li
            key={t.name}
            className="flex items-center gap-3 px-5 py-3 text-sm"
          >
            <div className="min-w-0 flex-1">
              <p className="font-mono text-xs font-medium">{t.name}</p>
              <p className="mt-0.5 text-xs text-ink-muted">
                {t.locked_reason ?? t.description}
              </p>
            </div>
            <Badge tone={t.enabled ? "success" : "danger"}>
              {t.enabled ? "On" : "Off"}
            </Badge>
            <Button
              variant={t.enabled ? "danger" : "secondary"}
              disabled={!!t.locked_reason || busy === t.name}
              onClick={() => toggle(t.name, !t.enabled)}
              aria-label={`Switch ${t.enabled ? "off" : "on"} ${t.name}`}
            >
              {t.enabled ? "Switch off" : "Switch on"}
            </Button>
          </li>
        ))}
      </ul>
    </Card>
  );
}

function describe(details: Record<string, unknown> | null): string {
  if (!details) return "";
  const text = JSON.stringify(details);
  return text.length > 140 ? `${text.slice(0, 140)}…` : text;
}

function AuditCard({ version }: { version: number }) {
  const [offset, setOffset] = useState(0);
  const log = useAsync(
    () => listAuditLog({ limit: PAGE_SIZE, offset }),
    [offset, version],
  );
  const page = log.data;
  return (
    <Card>
      <CardHeader
        title="Audit log"
        description="Sign-ins, approvals, tool calls and admin changes, newest first."
      />
      {log.error && (
        <div className="p-4">
          <ErrorBanner message={log.error.message} onRetry={log.reload} />
        </div>
      )}
      {log.loading && !page && (
        <div className="p-6">
          <Skeleton className="h-24" />
        </div>
      )}
      <ul className={cn("divide-y divide-line", log.loading && "opacity-60")}>
        {page?.items.map((e) => (
          <li key={e.id} className="px-5 py-3 text-sm">
            <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
              <span className="font-mono text-xs font-medium">{e.action}</span>
              <span className="text-xs text-ink-muted">
                {e.user_email ?? "system"}
              </span>
              <span className="ml-auto text-xs text-ink-muted">
                {formatDateTime(e.created_at)}
              </span>
            </div>
            {e.details && (
              <p className="mt-1 break-all font-mono text-[11px] text-ink-muted">
                {describe(e.details)}
              </p>
            )}
          </li>
        ))}
      </ul>
      {page && (
        <Pagination
          total={page.total}
          limit={PAGE_SIZE}
          offset={offset}
          onChange={setOffset}
        />
      )}
    </Card>
  );
}

export default function AdminPage() {
  // Bumped after a change elsewhere on the page, so the audit log shows it without a reload.
  const [version, setVersion] = useState(0);
  const [role, setRole] = useState<UserRole | null>(null);
  return (
    <>
      <PageHeader
        icon={UserCog}
        tone="brand"
        title="Admin"
        description="Manage who can do what, and see what has happened."
      />
      <div className="space-y-6">
        <RolesSection selected={role} onSelect={setRole} version={version} />
        {/* Keyed by the filter, so picking a role starts again at the first page. */}
        <UsersCard
          key={role ?? "all"}
          role={role}
          onChanged={() => setVersion((v) => v + 1)}
        />
        <ToolsCard onChanged={() => setVersion((v) => v + 1)} />
        <AuditCard version={version} />
      </div>
    </>
  );
}
