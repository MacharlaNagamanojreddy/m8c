import { ArrowRight, CheckSquare, Gauge, ShieldCheck, Sparkles, Workflow } from "lucide-react";
import { motion } from "motion/react";
import { Link } from "react-router";

import { CountUp, Stagger, StaggerItem, TiltCard } from "../components/motion";
import SystemStatusCard from "../components/SystemStatusCard";
import { Hero3D } from "../components/three";
import { GlassIcon, Skeleton } from "../components/ui";
import { useAuth } from "../hooks/useAuth";
import { useDashboardStats } from "../hooks/useDashboardStats";

const PIPELINE = [
  { icon: Sparkles, title: "Plan", body: "The planner turns a request into a validated, typed execution plan.", tone: "brand" as const },
  { icon: Workflow, title: "Execute", body: "Steps run through a permission-checked tool registry, with retries.", tone: "cyan" as const },
  { icon: ShieldCheck, title: "Approve", body: "Sensitive actions pause the workflow until a person approves or rejects.", tone: "violet" as const },
];

function Stat({ label, value, suffix, icon, tone, to, loading }: { label: string; value: number | null; suffix?: string; icon: typeof Gauge; tone: "brand" | "amber" | "violet" | "cyan"; to: string; loading: boolean }) {
  return (
    <StaggerItem>
      <TiltCard className="glass rounded-3xl">
        <Link to={to} className="block rounded-3xl p-5 focus-visible:outline-offset-4">
          <div className="flex items-center justify-between">
            <GlassIcon icon={icon} tone={tone} />
            <ArrowRight className="size-4 text-ink-muted transition-transform group-hover:translate-x-1" aria-hidden />
          </div>
          <div className="mt-5 text-4xl font-semibold tracking-tight">
            {loading ? <Skeleton className="h-10 w-16" /> : value === null ? <span className="text-ink-muted">–</span> : <CountUp value={value} />}
            {suffix && !loading && value !== null && <span className="ml-1 text-lg font-medium text-ink-muted">{suffix}</span>}
          </div>
          <p className="mt-1 text-sm text-ink-muted">{label}</p>
        </Link>
      </TiltCard>
    </StaggerItem>
  );
}

export default function DashboardPage() {
  const { user } = useAuth();
  const first = user?.full_name.split(" ")[0] ?? "there";
  const stats = useDashboardStats();
  const s = stats.data;

  return (
    <>
      <section className="glass-strong glow-border relative mb-8 overflow-hidden rounded-[2rem]">
        <div aria-hidden className="pointer-events-none absolute -left-24 -top-24 size-80 rounded-full bg-brand-500/30 blur-3xl" />
        <Hero3D className="pointer-events-none absolute inset-y-0 right-0 hidden w-[50%] lg:block" />
        <div className="relative z-10 max-w-lg p-8 sm:p-12">
          <motion.p
            initial={{ opacity: 0, x: -12 }}
            animate={{ opacity: 1, x: 0 }}
            className="inline-flex items-center gap-2 rounded-full border border-edge bg-glass px-3 py-1 text-xs font-semibold uppercase tracking-widest text-brand-300"
          >
            <span className="size-1.5 animate-pulse rounded-full bg-cyan-300" /> Human in the loop
          </motion.p>
          <motion.h1
            initial={{ opacity: 0, y: 22 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.7, delay: 0.1, ease: [0.2, 0.8, 0.2, 1] }}
            className="text-gradient mt-5 text-4xl font-semibold leading-[1.08] tracking-tight sm:text-5xl"
          >
            Welcome back, {first}
          </motion.h1>
          <motion.p
            initial={{ opacity: 0, y: 16 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.7, delay: 0.25, ease: [0.2, 0.8, 0.2, 1] }}
            className="mt-4 text-base leading-relaxed text-ink-muted"
          >
            Agents plan and act. You decide what is sensitive: anything that sends, changes or deletes pauses for your approval first.
          </motion.p>
          <motion.div
            initial={{ opacity: 0, y: 16 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.7, delay: 0.4, ease: [0.2, 0.8, 0.2, 1] }}
            className="mt-8 flex flex-wrap gap-3"
          >
            <Link to="/workspace" className="btn-primary rounded-xl px-5 py-2.5 text-sm font-semibold">
              Open Agent Workspace
            </Link>
            <Link to="/tools" className="btn-glass rounded-xl px-5 py-2.5 text-sm font-semibold">
              Browse tools
            </Link>
          </motion.div>
        </div>
      </section>

      <Stagger className="mb-8 grid gap-5 sm:grid-cols-2 xl:grid-cols-5" delay={0.2}>
        <Stat label="Workflows" value={s?.workflows ?? null} icon={Workflow} tone="brand" to="/workflows" loading={stats.loading && !s} />
        <Stat label="Pending approvals" value={s?.pendingApprovals ?? null} icon={ShieldCheck} tone="violet" to="/approvals" loading={stats.loading && !s} />
        <Stat label="Completed runs" value={s?.completed ?? null} icon={Sparkles} tone="cyan" to="/history" loading={stats.loading && !s} />
        <Stat label="Open tasks" value={s?.openTasks ?? null} icon={CheckSquare} tone="amber" to="/tasks" loading={stats.loading && !s} />
      </Stagger>

      <div className="grid gap-6 lg:grid-cols-5">
        <Stagger as="ol" className="relative grid gap-5 sm:grid-cols-3 lg:col-span-3" delay={0.3}>
          {PIPELINE.map(({ icon, title, body, tone }, i) => (
            <StaggerItem as="li" key={title}>
              <TiltCard className="glass h-full rounded-3xl p-6">
                <GlassIcon icon={icon} tone={tone} />
                <p className="mt-5 text-xs font-semibold uppercase tracking-widest text-ink-muted">Step {i + 1}</p>
                <p className="mt-1 text-lg font-semibold">{title}</p>
                <p className="mt-2 text-sm leading-relaxed text-ink-muted">{body}</p>
              </TiltCard>
            </StaggerItem>
          ))}
        </Stagger>
        <div className="space-y-6 lg:col-span-2">
          <div className="glass rounded-3xl">
            <p className="px-6 pt-5 text-sm font-semibold">Recent workflows</p>
            {s && s.recent.length === 0 && <p className="px-6 py-5 text-sm text-ink-muted">No workflows yet. Start in the Agent Workspace.</p>}
            <ul className="divide-y divide-line px-2 py-2">
              {s?.recent.map((w) => (
                <li key={w.id}>
                  <Link to={`/workflows/${w.id}`} className="row flex items-center justify-between gap-3 px-4 py-2.5 text-sm">
                    <span className="truncate">{w.title}</span>
                    <span className="text-xs text-ink-muted">{w.status.replace("_", " ")}</span>
                  </Link>
                </li>
              ))}
            </ul>
          </div>
          <SystemStatusCard />
        </div>
      </div>
    </>
  );
}
