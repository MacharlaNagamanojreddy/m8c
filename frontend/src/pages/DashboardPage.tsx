import { ShieldCheck, Sparkles, Workflow } from "lucide-react";

import SystemStatusCard from "../components/SystemStatusCard";
import { Card, CardHeader, PageHeader } from "../components/ui";

const PIPELINE = [
  { icon: Sparkles, title: "Plan", body: "The planner turns a request into a validated, typed execution plan." },
  { icon: Workflow, title: "Execute", body: "Steps run through a permission-checked tool registry, with retries." },
  { icon: ShieldCheck, title: "Approve", body: "Sensitive actions pause the workflow until a person approves or rejects." },
];

export default function DashboardPage() {
  return (
    <>
      <PageHeader
        title="Dashboard"
        description="Workflow metrics, pending approvals and recent executions appear here once workflows exist (Milestone 9)."
      />
      <div className="grid gap-6 lg:grid-cols-5">
        <div className="lg:col-span-3">
          <Card>
            <CardHeader title="How the platform works" description="Every workflow follows the same controlled path." />
            <ol className="grid gap-px bg-line xl:grid-cols-3">
              {PIPELINE.map(({ icon: Icon, title, body }, i) => (
                <li key={title} className="bg-surface px-5 py-4">
                  <div className="flex items-center gap-2">
                    <span className="flex size-7 items-center justify-center rounded-md bg-brand-50 text-brand-700">
                      <Icon className="size-4" aria-hidden />
                    </span>
                    <p className="text-sm font-semibold">
                      {i + 1}. {title}
                    </p>
                  </div>
                  <p className="mt-2 text-sm text-ink-muted">{body}</p>
                </li>
              ))}
            </ol>
          </Card>
        </div>
        <div className="lg:col-span-2">
          <SystemStatusCard />
        </div>
      </div>
    </>
  );
}
