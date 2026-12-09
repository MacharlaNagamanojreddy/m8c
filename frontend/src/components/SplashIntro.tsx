import { AnimatePresence, MotionConfig, motion } from "motion/react";
import { lazy, Suspense, useEffect, useState } from "react";

import { canRender3D } from "../lib/webgl";

// three.js is large: the 3D mark loads in its own chunk and only when WebGL is usable.
const Logo3D = lazy(() => import("./Logo3D"));

/** Replace public/app-logo.png (or change this path) to use a different logo. */
export const LOGO_SRC = "/app-logo.png";
// Set to "1" in sessionStorage (automation, screenshots) to suppress the intro. Normal visitors see it
// on every page load and hard refresh.
const SKIP_KEY = "m8c.intro.skip";
const REPLAY_EVENT = "m8c:replay-intro";

/** Play the opening animation again (used by the account menu). */
export function replayIntro(): void {
  window.dispatchEvent(new Event(REPLAY_EVENT));
}
const DURATION_2D_MS = 2400;
const DURATION_3D_MS = 6200; // glyphs draw in ~3.6s, then the wordmark and a short hold

function shouldPlay(): boolean {
  if (typeof window === "undefined") return false;
  try {
    return sessionStorage.getItem(SKIP_KEY) !== "1";
  } catch {
    return true;
  }
}

/** Full-screen opening animation, played on every page load and hard refresh (a calm fade under Reduce motion). Click or press a key to skip. */
export default function SplashIntro() {
  const [visible, setVisible] = useState(shouldPlay);
  const [use3D] = useState(canRender3D);

  useEffect(() => {
    const replay = () => setVisible(true);
    window.addEventListener(REPLAY_EVENT, replay);
    return () => window.removeEventListener(REPLAY_EVENT, replay);
  }, []);

  useEffect(() => {
    if (!visible) return;
    const timer = window.setTimeout(
      () => setVisible(false),
      use3D ? DURATION_3D_MS : DURATION_2D_MS,
    );
    const skip = () => setVisible(false);
    window.addEventListener("keydown", skip);
    return () => {
      window.clearTimeout(timer);
      window.removeEventListener("keydown", skip);
    };
  }, [visible, use3D]);

  // reducedMotion="user": people who turned on Reduce motion still see the intro, but as a calm fade
  // (opacity only, no movement); the 3D scene is not used for them.
  return (
    <MotionConfig reducedMotion="user">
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
            {use3D ? (
              <Mark3D />
            ) : (
              <>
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
                    transition={{
                      type: "spring",
                      stiffness: 140,
                      damping: 14,
                      delay: 0.15,
                    }}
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
              </>
            )}
          </motion.div>
        )}
      </AnimatePresence>
    </MotionConfig>
  );
}

/** The 3D M8C mark with its wordmark, rule and skip hint. */
function Mark3D() {
  return (
    <>
      <Suspense fallback={null}>
        <Logo3D className="absolute inset-0" />
      </Suspense>
      <div className="pointer-events-none absolute inset-x-0 top-[71%] text-center">
        <motion.p
          className="inline-block bg-gradient-to-b from-white from-20% to-[#9fb0c6] bg-clip-text text-[clamp(40px,7.2vw,92px)] font-semibold leading-none text-transparent"
          initial={{
            opacity: 0,
            letterSpacing: "0.7em",
            filter: "blur(8px)",
            marginRight: "-0.7em",
          }}
          animate={{
            opacity: 1,
            letterSpacing: "0.34em",
            filter: "blur(0px)",
            marginRight: "-0.34em",
          }}
          transition={{ duration: 1.6, delay: 2.5, ease: [0.2, 0.8, 0.2, 1] }}
        >
          M8C
        </motion.p>
        <motion.div
          className="mx-auto mt-5 h-px bg-gradient-to-r from-transparent via-teal-400 to-transparent"
          initial={{ width: 0 }}
          animate={{ width: "min(40vw, 420px)" }}
          transition={{ duration: 1.6, delay: 3.6, ease: [0.2, 0.8, 0.2, 1] }}
        />
      </div>
      <motion.p
        className="pointer-events-none absolute inset-x-0 bottom-6 text-center text-[11px] uppercase tracking-[0.24em] text-white/40"
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        transition={{ duration: 1.5, delay: 4.6 }}
      >
        Click or press any key to skip
      </motion.p>
    </>
  );
}
