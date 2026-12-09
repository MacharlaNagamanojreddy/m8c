import { ShieldCheck, Sparkles, Workflow } from "lucide-react";
import type { ReactNode } from "react";

const POINTS = [
  { icon: Sparkles, text: "Describe a business task; the agent plans the steps." },
  { icon: Workflow, text: "Each step runs through permission-checked tools." },
  { icon: ShieldCheck, text: "Nothing sensitive happens until you approve it." },
];

export default function AuthLayout({ title, subtitle, children }: { title: string; subtitle: string; children: ReactNode }) {
  return (
    <div className="grid min-h-dvh lg:grid-cols-[1fr_1.1fr]">
      <aside className="hidden flex-col justify-between border-r border-line bg-surface p-10 lg:flex">
        <div className="flex items-center gap-2.5">
          <img src="/favicon.svg" alt="" className="size-8" />
          <span className="font-semibold">Agentic Automation</span>
        </div>
        <div className="max-w-sm">
          <h2 className="text-2xl font-semibold tracking-tight">Business automation with a person in the loop.</h2>
          <ul className="mt-8 space-y-4">
            {POINTS.map(({ icon: Icon, text }) => (
              <li key={text} className="flex gap-3 text-sm text-ink-muted">
                <span className="flex size-7 shrink-0 items-center justify-center rounded-md bg-brand-50 text-brand-700">
                  <Icon className="size-4" aria-hidden />
                </span>
                <span className="pt-1">{text}</span>
              </li>
            ))}
          </ul>
        </div>
        <p className="text-xs text-ink-muted">Python · FastAPI · LangGraph · React</p>
      </aside>

      <main className="flex items-center justify-center px-4 py-12 sm:px-8">
        <div className="w-full max-w-sm">
          <div className="mb-8 flex items-center gap-2.5 lg:hidden">
            <img src="/favicon.svg" alt="" className="size-8" />
            <span className="font-semibold">Agentic Automation</span>
          </div>
          <h1 className="text-xl font-semibold tracking-tight">{title}</h1>
          <p className="mt-1 text-sm text-ink-muted">{subtitle}</p>
          <div className="mt-8">{children}</div>
        </div>
      </main>
    </div>
  );
}
