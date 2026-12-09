import { ShieldCheck, Sparkles, Workflow } from "lucide-react";
import { motion } from "motion/react";
import type { ReactNode } from "react";

import { Stagger, StaggerItem } from "../components/motion";
import ThemeToggle from "../components/ThemeToggle";
import { Hero3D } from "../components/three";

const POINTS = [
  { icon: Sparkles, text: "Describe a business task; the agent plans the steps." },
  { icon: Workflow, text: "Each step runs through permission-checked tools." },
  { icon: ShieldCheck, text: "Nothing sensitive happens until you approve it." },
];

export default function AuthLayout({ title, subtitle, children }: { title: string; subtitle: string; children: ReactNode }) {
  return (
    <div className="relative grid min-h-dvh lg:grid-cols-[1.2fr_1fr]">
      <div className="absolute right-4 top-4 z-20">
        <ThemeToggle />
      </div>

      <aside className="relative hidden min-h-dvh flex-col justify-between overflow-hidden p-10 lg:flex">
        <div className="relative z-10 flex items-center gap-3">
          <span className="relative grid size-10 place-items-center">
            <span aria-hidden className="absolute inset-0 rounded-xl bg-brand-500/60 blur-lg" />
            <img src="/favicon.svg" alt="" className="relative size-10" />
          </span>
          <span className="text-lg font-semibold tracking-tight">Agentic Automation</span>
        </div>

        {/* The 3D core fills the panel behind the copy. */}
        <Hero3D className="pointer-events-none absolute inset-x-0 top-[6%] h-[62%]" />

        <div className="relative z-10 mt-auto max-w-lg">
          <motion.h2
            initial={{ opacity: 0, y: 24 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.7, ease: [0.2, 0.8, 0.2, 1], delay: 0.15 }}
            className="text-gradient text-4xl font-semibold leading-[1.1] tracking-tight xl:text-5xl"
          >
            Business automation with a person in the loop.
          </motion.h2>
          <Stagger as="ul" className="mt-7 space-y-3" delay={0.4}>
            {POINTS.map(({ icon: Icon, text }) => (
              <StaggerItem as="li" key={text} className="flex items-center gap-3 text-sm text-ink-muted">
                <span className="glass grid size-9 shrink-0 place-items-center rounded-xl text-brand-300">
                  <Icon className="size-4" aria-hidden />
                </span>
                {text}
              </StaggerItem>
            ))}
          </Stagger>
        </div>
      </aside>

      <main className="relative z-10 flex items-center justify-center px-4 py-14 sm:px-8">
        <motion.div
          initial={{ opacity: 0, y: 30, scale: 0.97 }}
          animate={{ opacity: 1, y: 0, scale: 1 }}
          transition={{ duration: 0.65, ease: [0.2, 0.8, 0.2, 1] }}
          className="glass-strong glow-border w-full max-w-md rounded-3xl p-8 sm:p-9"
        >
          <div className="mb-7 flex items-center gap-2.5 lg:hidden">
            <img src="/favicon.svg" alt="" className="size-9" />
            <span className="font-semibold">Agentic Automation</span>
          </div>
          <h1 className="text-gradient text-3xl font-semibold tracking-tight">{title}</h1>
          <p className="mt-1.5 text-sm text-ink-muted">{subtitle}</p>
          <div className="mt-8">{children}</div>
        </motion.div>
      </main>
    </div>
  );
}
