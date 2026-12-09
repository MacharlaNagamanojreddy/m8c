import type { LucideIcon } from "lucide-react";
import { motion } from "motion/react";
import type { ReactNode } from "react";

import type { Tone } from "../lib/labels";
import { cn } from "./cn";

export { cn };

/** A frosted panel. */
export function Card({ children, className }: { children: ReactNode; className?: string }) {
  return <section className={cn("glass rounded-3xl", className)}>{children}</section>;
}

export function CardHeader({ title, description, action }: { title: string; description?: string; action?: ReactNode }) {
  return (
    <header className="flex items-start justify-between gap-4 border-b border-line px-6 py-4">
      <div>
        <h2 className="text-sm font-semibold tracking-wide text-ink">{title}</h2>
        {description && <p className="mt-0.5 text-sm text-ink-muted">{description}</p>}
      </div>
      {action}
    </header>
  );
}

type IconTone = "brand" | "amber" | "violet" | "cyan" | "rose";

/** A beveled glass tile holding an icon, with a coloured glow underneath. */
export function GlassIcon({ icon: Icon, tone = "brand", className }: { icon: LucideIcon; tone?: IconTone; className?: string }) {
  const glow = {
    brand: "from-brand-400 to-indigo-600 shadow-[0_10px_26px_-6px_rgb(79_124_255/0.9)]",
    amber: "from-amber-300 to-orange-500 shadow-[0_10px_26px_-6px_rgb(251_146_60/0.85)]",
    violet: "from-fuchsia-400 to-violet-600 shadow-[0_10px_26px_-6px_rgb(168_85_247/0.85)]",
    cyan: "from-cyan-300 to-sky-600 shadow-[0_10px_26px_-6px_rgb(34_211_238/0.8)]",
    rose: "from-rose-300 to-pink-600 shadow-[0_10px_26px_-6px_rgb(244_63_94/0.8)]",
  }[tone];
  return (
    <span
      className={cn(
        "relative grid size-11 shrink-0 place-items-center rounded-2xl bg-gradient-to-br text-white ring-1 ring-white/30",
        "before:absolute before:inset-x-1 before:top-0.5 before:h-1/2 before:rounded-t-2xl before:bg-gradient-to-b before:from-white/45 before:to-transparent",
        glow,
        className,
      )}
    >
      <Icon className="relative size-5" aria-hidden />
    </span>
  );
}

export function PageHeader({ title, description, actions, icon, tone }: { title: string; description?: string; actions?: ReactNode; icon?: LucideIcon; tone?: IconTone }) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 14 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.5, ease: [0.2, 0.8, 0.2, 1] }}
      className="mb-8 flex flex-wrap items-end justify-between gap-4"
    >
      <div className="flex items-start gap-4">
        {icon && <GlassIcon icon={icon} tone={tone} className="mt-1 hidden sm:grid" />}
        <div>
          <h1 className="text-gradient text-3xl font-semibold tracking-tight sm:text-4xl">{title}</h1>
          {description && <p className="mt-2 max-w-2xl text-sm leading-relaxed text-ink-muted">{description}</p>}
        </div>
      </div>
      {actions && <div className="flex items-center gap-2">{actions}</div>}
    </motion.div>
  );
}

const TONES: Record<Tone, string> = {
  success: "bg-success/12 text-success ring-success/30",
  warning: "bg-warning/12 text-warning ring-warning/30",
  danger: "bg-danger/12 text-danger ring-danger/30",
  neutral: "bg-glass-hi text-ink-muted ring-edge",
  info: "bg-info/12 text-info ring-info/30",
};
const DOTS: Record<Tone, string> = {
  success: "bg-success",
  warning: "bg-warning",
  danger: "bg-danger",
  neutral: "bg-ink-muted",
  info: "bg-info",
};

export function Badge({ tone = "neutral", children, pulse }: { tone?: Tone; children: ReactNode; pulse?: boolean }) {
  return (
    <span className={cn("inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-xs font-medium ring-1 ring-inset backdrop-blur-md", TONES[tone])}>
      <span className="relative flex size-1.5">
        {pulse && <span aria-hidden className={cn("absolute inset-0 animate-ping-slow rounded-full", DOTS[tone])} />}
        <span aria-hidden className={cn("relative size-1.5 rounded-full", DOTS[tone])} />
      </span>
      {children}
    </span>
  );
}

export function Button({
  children,
  variant = "secondary",
  className,
  ...props
}: React.ButtonHTMLAttributes<HTMLButtonElement> & { variant?: "primary" | "secondary" | "danger" | "ghost" }) {
  return (
    <button
      type="button"
      className={cn(
        "inline-flex items-center justify-center gap-2 whitespace-nowrap rounded-xl px-4 py-2 text-sm font-medium disabled:cursor-not-allowed disabled:opacity-50",
        { primary: "btn-primary", secondary: "btn-glass text-ink", danger: "btn-danger", ghost: "text-ink-muted transition-colors hover:bg-glass-hi hover:text-ink" }[variant],
        className,
      )}
      {...props}
    >
      {children}
    </button>
  );
}

export function EmptyState({ icon, title, body, action }: { icon: ReactNode; title: string; body: string; action?: ReactNode }) {
  return (
    <div className="flex flex-col items-center px-6 py-16 text-center">
      <motion.span
        animate={{ y: [0, -8, 0] }}
        transition={{ duration: 4, repeat: Infinity, ease: "easeInOut" }}
        className="glass grid size-14 place-items-center rounded-2xl text-brand-300"
      >
        {icon}
      </motion.span>
      <p className="mt-5 text-base font-semibold">{title}</p>
      <p className="mt-1 max-w-sm text-sm text-ink-muted">{body}</p>
      {action && <div className="mt-5">{action}</div>}
    </div>
  );
}

export function Pagination({ total, limit, offset, onChange }: { total: number; limit: number; offset: number; onChange: (offset: number) => void }) {
  if (total <= limit) return null;
  const from = offset + 1;
  const to = Math.min(offset + limit, total);
  return (
    <nav aria-label="Pagination" className="flex items-center justify-between border-t border-line px-6 py-3 text-sm text-ink-muted">
      <span>
        {from}–{to} of {total}
      </span>
      <div className="flex gap-2">
        <Button onClick={() => onChange(Math.max(0, offset - limit))} disabled={offset === 0}>
          Previous
        </Button>
        <Button onClick={() => onChange(offset + limit)} disabled={to >= total}>
          Next
        </Button>
      </div>
    </nav>
  );
}

export function ErrorBanner({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div role="alert" className="flex items-center justify-between gap-4 rounded-2xl border border-danger/30 bg-danger/10 px-4 py-3 text-sm text-danger backdrop-blur-md">
      <span>{message}</span>
      {onRetry && (
        <button type="button" onClick={onRetry} className="font-semibold underline underline-offset-2">
          Retry
        </button>
      )}
    </div>
  );
}

export function Skeleton({ className }: { className?: string }) {
  return <div aria-hidden className={cn("skeleton", className)} />;
}
