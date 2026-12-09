import { Settings } from "lucide-react";

import SystemStatusCard from "../components/SystemStatusCard";
import ThemeToggle from "../components/ThemeToggle";
import { Badge, Card, CardHeader, PageHeader, Skeleton } from "../components/ui";
import { useAsync } from "../hooks/useAsync";
import { useAuth } from "../hooks/useAuth";
import { formatDateTime } from "../lib/format";
import { listTools } from "../services/tools";

export default function SettingsPage() {
  const { user } = useAuth();
  const tools = useAsync(listTools);
  return (
    <>
      <PageHeader icon={Settings} tone="brand" title="Settings" description="Your profile, appearance and which integrations are really connected." />
      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader title="Profile" />
          <dl className="grid grid-cols-[8rem_1fr] gap-y-3 px-6 py-5 text-sm">
            <dt className="text-ink-muted">Name</dt><dd>{user?.full_name}</dd>
            <dt className="text-ink-muted">Email</dt><dd>{user?.email}</dd>
            <dt className="text-ink-muted">Role</dt><dd><Badge tone="info">{user?.role}</Badge></dd>
            <dt className="text-ink-muted">Last sign-in</dt><dd>{user?.last_login_at ? formatDateTime(user.last_login_at) : "–"}</dd>
          </dl>
          <div className="flex items-center justify-between border-t border-line px-6 py-4 text-sm">
            <span>Appearance</span>
            <ThemeToggle />
          </div>
        </Card>
        <SystemStatusCard />
        <Card className="lg:col-span-2">
          <CardHeader title="Integrations" description="Configured on the server through environment variables. Secrets are never shown here." />
          {tools.loading && !tools.data && <div className="p-6"><Skeleton className="h-20" /></div>}
          <ul className="divide-y divide-line">
            {tools.data?.map((t) => (
              <li key={t.name} className="flex items-center justify-between gap-3 px-6 py-3 text-sm">
                <div>
                  <p className="font-medium">{t.name}</p>
                  {!t.available && t.unavailable_reason && <p className="text-xs text-ink-muted">{t.unavailable_reason}</p>}
                </div>
                <Badge tone={t.available ? "success" : "neutral"}>{t.available ? "Ready" : "Not available"}</Badge>
              </li>
            ))}
          </ul>
        </Card>
      </div>
    </>
  );
}
