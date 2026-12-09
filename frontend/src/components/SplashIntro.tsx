import { AnimatePresence, motion } from "motion/react";
import { useEffect, useState } from "react";

/** Replace public/logo.svg (or change this path) to use a different logo. */
export const LOGO_SRC = "/logo.svg";
const SEEN_KEY = "m8c.intro.seen";
const DURATION_MS = 2400;

function shouldPlay(): boolean {
  if (typeof window === "undefined") return false;
  if (window.matchMedia?.("(prefers-reduced-motion: reduce)").matches) return false;
  try {
    return sessionStorage.getItem(SEEN_KEY) !== "1";
  } catch {
    return false;
  }
}

/** Full-screen opening animation, played once per browser session. Click or press a key to skip. */
export default function SplashIntro() {
  const [visible, setVisible] = useState(shouldPlay);

  useEffect(() => {
    if (!visible) return;
    try {
      sessionStorage.setItem(SEEN_KEY, "1");
    } catch {
      /* private mode: the intro just plays again next time */
    }
    const timer = window.setTimeout(() => setVisible(false), DURATION_MS);
    const skip = () => setVisible(false);
    window.addEventListener("keydown", skip);
    return () => {
      window.clearTimeout(timer);
      window.removeEventListener("keydown", skip);
    };
  }, [visible]);

  return (
    <AnimatePresence>
      {visible && (
        <motion.div
          data-testid="splash-intro"
          role="presentation"
          onClick={() => setVisible(false)}
          className="fixed inset-0 z-[100] grid cursor-pointer place-items-center overflow-hidden bg-[#070a14]"
          initial={{ opacity: 1 }}
          exit={{ opacity: 0, scale: 1.04, filter: "blur(8px)" }}
          transition={{ duration: 0.6, ease: "easeInOut" }}
        >
          <motion.span
            aria-hidden
            className="absolute size-[34rem] rounded-full bg-brand-500/30 blur-3xl"
            initial={{ scale: 0.3, opacity: 0 }}
            animate={{ scale: [0.3, 1, 1.15], opacity: [0, 0.9, 0.6] }}
            transition={{ duration: 2.2, ease: "easeOut" }}
          />
          <motion.span
            aria-hidden
            className="absolute size-56 rounded-full border border-white/20"
            initial={{ scale: 0.4, opacity: 0.9 }}
            animate={{ scale: 2.6, opacity: 0 }}
            transition={{ duration: 1.8, ease: "easeOut", delay: 0.35 }}
          />
          <div className="relative flex flex-col items-center gap-6">
            <motion.img
              src={LOGO_SRC}
              alt="M8C"
              className="size-28 drop-shadow-[0_0_40px_rgba(96,165,250,0.6)]"
              initial={{ scale: 0.4, opacity: 0, rotateY: -90 }}
              animate={{ scale: 1, opacity: 1, rotateY: 0 }}
              transition={{ type: "spring", stiffness: 140, damping: 14, delay: 0.15 }}
            />
            <motion.p
              className="text-3xl font-bold tracking-[0.35em] text-white"
              initial={{ opacity: 0, y: 14, letterSpacing: "0.9em" }}
              animate={{ opacity: 1, y: 0, letterSpacing: "0.35em" }}
              transition={{ duration: 0.9, delay: 0.7, ease: "easeOut" }}
            >
              M8C
            </motion.p>
            <motion.p
              className="text-sm text-white/60"
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              transition={{ duration: 0.8, delay: 1.2 }}
            >
              AI agents. You stay in control.
            </motion.p>
          </div>
        </motion.div>
      )}
    </AnimatePresence>
  );
}
