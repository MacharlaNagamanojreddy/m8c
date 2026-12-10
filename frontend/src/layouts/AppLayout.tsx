import { Menu, X } from "lucide-react";
import { AnimatePresence, motion } from "motion/react";
import { useState } from "react";
import { NavLink, Outlet, useLocation } from "react-router";

import { cn } from "../components/cn";
import { PageTransition } from "../components/motion";
import ThemeToggle from "../components/ThemeToggle";
import UserMenu from "../components/UserMenu";
import VerifyEmailBanner from "../components/VerifyEmailBanner";
import { useAuth } from "../hooks/useAuth";
import { NAV_ITEMS } from "../navigation";

function Brand() {
  return (
    <div className="flex items-center gap-3 px-2">
      <span className="relative grid size-10 place-items-center">
        <span aria-hidden className="absolute inset-0 rounded-xl bg-brand-500/50 blur-lg" />
        <img src="/app-logo.png" alt="" className="relative size-10 drop-shadow-[0_6px_14px_rgb(79_124_255/0.6)]" />
      </span>
      <div className="leading-tight">
        <p className="text-sm font-semibold tracking-tight">M8C</p>
        <p className="text-xs text-ink-muted">Business workflows</p>
      </div>
    </div>
  );
}

function Nav({ onNavigate, idPrefix }: { onNavigate?: () => void; idPrefix: string }) {
  const { user } = useAuth();
  const items = NAV_ITEMS.filter((item) => !item.adminOnly || user?.role === "admin");
  return (
    <nav aria-label="Main" className="mt-8 flex flex-col gap-1">
      {items.map(({ to, label, icon: Icon }) => (
        <NavLink key={to} to={to} end={to === "/"} onClick={onNavigate} className="group relative rounded-xl">
          {({ isActive }) => (
            <span className={cn("relative flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition-colors", isActive ? "text-ink" : "text-ink-muted group-hover:text-ink")}>
              {isActive && (
                <motion.span
                  layoutId={`${idPrefix}-pill`}
                  transition={{ type: "spring", stiffness: 420, damping: 34 }}
                  className="absolute inset-0 rounded-xl border border-edge bg-gradient-to-r from-brand-500/30 via-indigo-500/20 to-transparent shadow-[0_8px_24px_-10px_rgb(79_124_255/0.8),inset_0_1px_0_rgb(255_255_255/0.2)]"
                />
              )}
              {isActive && <span aria-hidden className="absolute -left-1 top-2 bottom-2 w-1 rounded-full bg-gradient-to-b from-cyan-300 to-brand-500 shadow-[0_0_14px_rgb(79_124_255)]" />}
              <Icon className="relative size-[18px] shrink-0 transition-transform duration-300 group-hover:scale-110 group-hover:-rotate-6" aria-hidden />
              <span className="relative">{label}</span>
            </span>
          )}
        </NavLink>
      ))}
    </nav>
  );
}

export default function AppLayout() {
  const [open, setOpen] = useState(false);
  const { pathname } = useLocation();
  const { user } = useAuth();
  const current = NAV_ITEMS.find((item) => (item.to === "/" ? pathname === "/" : pathname.startsWith(item.to)));

  return (
    <div className="min-h-dvh">
      <aside className="glass fixed inset-y-3 left-3 hidden w-64 flex-col rounded-3xl px-3 py-5 lg:flex">
        <Brand />
        <Nav idPrefix="desktop" />
        <p className="mt-auto px-3 text-[11px] leading-relaxed text-ink-muted">Nothing sensitive runs until you approve it.</p>
      </aside>

      <AnimatePresence>
        {open && (
          <div className="fixed inset-0 z-40 lg:hidden" role="dialog" aria-modal="true" aria-label="Navigation">
            <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} className="absolute inset-0 bg-black/50 backdrop-blur-sm" onClick={() => setOpen(false)} />
            <motion.aside
              initial={{ x: -300 }}
              animate={{ x: 0 }}
              exit={{ x: -300 }}
              transition={{ type: "spring", stiffness: 340, damping: 34 }}
              className="glass-strong absolute inset-y-2 left-2 w-72 rounded-3xl px-3 py-5"
            >
              <div className="flex items-center justify-between">
                <Brand />
                <button className="rounded-lg p-1.5 text-ink-muted hover:bg-glass-hi" onClick={() => setOpen(false)} aria-label="Close navigation">
                  <X className="size-5" />
                </button>
              </div>
              <Nav idPrefix="mobile" onNavigate={() => setOpen(false)} />
            </motion.aside>
          </div>
        )}
      </AnimatePresence>

      <div className="lg:pl-[17.5rem]">
        <header className="glass sticky top-3 z-30 mx-3 mt-3 flex h-16 items-center gap-3 rounded-2xl px-4 sm:px-5 lg:mx-4">
          <button className="btn-glass grid size-10 place-items-center rounded-xl lg:hidden" onClick={() => setOpen(true)} aria-label="Open navigation">
            <Menu className="size-5" />
          </button>
          <p className="text-sm text-ink-muted">
            Workspace <span className="mx-1.5 opacity-40">/</span>
            <span className="font-semibold text-ink">{current?.label ?? "Not found"}</span>
          </p>
          <div className="ml-auto flex items-center gap-2">
            <ThemeToggle />
            <UserMenu />
          </div>
        </header>
        {user?.role === "viewer" && (
          <p role="status" className="mx-3 mt-3 rounded-2xl border border-warning/30 bg-warning/10 px-4 py-2.5 text-sm lg:mx-4">
            Read-only account: you can look at everything, but not run workflows, approve actions or change tasks.
          </p>
        )}
        {user?.needs_verification && <VerifyEmailBanner />}
        <PageTransition key={pathname} className="mx-auto max-w-6xl px-4 py-9 sm:px-6">
          <Outlet />
        </PageTransition>
      </div>
    </div>
  );
}
