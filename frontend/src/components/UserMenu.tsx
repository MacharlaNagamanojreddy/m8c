import { LogOut, Play } from "lucide-react";
import { AnimatePresence, motion } from "motion/react";
import { useEffect, useRef, useState } from "react";

import { useAuth } from "../hooks/useAuth";
import { replayIntro } from "./SplashIntro";

function initials(name: string): string {
  const parts = name.trim().split(/\s+/);
  return ((parts[0]?.[0] ?? "") + (parts.length > 1 ? parts.at(-1)![0] : "")).toUpperCase();
}

export default function UserMenu() {
  const { user, logout } = useAuth();
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    const close = (e: MouseEvent | KeyboardEvent) => {
      if (e instanceof KeyboardEvent ? e.key === "Escape" : !ref.current?.contains(e.target as Node)) setOpen(false);
    };
    document.addEventListener("mousedown", close);
    document.addEventListener("keydown", close);
    return () => {
      document.removeEventListener("mousedown", close);
      document.removeEventListener("keydown", close);
    };
  }, [open]);

  if (!user) return null;

  return (
    <div className="relative" ref={ref}>
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        aria-haspopup="menu"
        aria-expanded={open}
        aria-label={`Account menu for ${user.full_name}`}
        className="btn-glass flex items-center gap-2.5 rounded-xl p-1 pr-3"
      >
        <span className="btn-primary grid size-8 place-items-center rounded-lg text-xs font-semibold">{initials(user.full_name)}</span>
        <span className="hidden text-sm font-medium sm:block">{user.full_name}</span>
      </button>
      <AnimatePresence>
        {open && (
          <motion.div
            role="menu"
            initial={{ opacity: 0, y: -8, scale: 0.96 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: -8, scale: 0.96 }}
            transition={{ duration: 0.16 }}
            className="glass-strong absolute right-0 z-50 mt-3 w-64 origin-top-right rounded-2xl p-1.5"
          >
            <div className="border-b border-line px-3 py-3">
              <p className="truncate text-sm font-semibold">{user.full_name}</p>
              <p className="truncate text-xs text-ink-muted">{user.email}</p>
            </div>
            <button
              role="menuitem"
              type="button"
              onClick={() => {
                setOpen(false);
                replayIntro();
              }}
              className="row mt-1 flex w-full items-center gap-2 rounded-xl px-3 py-2 text-sm"
            >
              <Play className="size-4" aria-hidden /> Replay intro
            </button>
            <button role="menuitem" type="button" onClick={logout} className="row flex w-full items-center gap-2 rounded-xl px-3 py-2 text-sm">
              <LogOut className="size-4" aria-hidden /> Sign out
            </button>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
