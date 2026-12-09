import { lazy, Suspense, useEffect, useState } from "react";

import { useTheme } from "../../hooks/useTheme";
import { canRender3D } from "../../lib/webgl";

// three.js is large, so it loads in its own chunk and never blocks first paint.
const AgentCoreScene = lazy(() => import("./AgentCoreScene"));
const BackgroundScene = lazy(() => import("./BackgroundScene"));

/** Mount children one frame after first paint so the 3D chunk never delays the UI. */
function useAfterPaint(): boolean {
  const [ready, setReady] = useState(false);
  useEffect(() => {
    const id = requestAnimationFrame(() => setReady(true));
    return () => cancelAnimationFrame(id);
  }, []);
  return ready;
}

function FallbackOrb({ className }: { className?: string }) {
  return (
    <div aria-hidden className={`grid place-items-center ${className ?? ""}`}>
      <div className="fallback-orb size-[38%] animate-float" />
    </div>
  );
}

/** The glass agent core. Falls back to a CSS orb without WebGL or with reduced motion. */
export function Hero3D({ className }: { className?: string }) {
  const ready = useAfterPaint();
  if (!canRender3D()) return <FallbackOrb className={className} />;
  return (
    <div aria-hidden className={className}>
      {ready && (
        <Suspense fallback={<FallbackOrb className="size-full" />}>
          <AgentCoreScene />
        </Suspense>
      )}
    </div>
  );
}

/** Fixed, non-interactive particle field behind the app. */
export function Background3D() {
  const { theme } = useTheme();
  const ready = useAfterPaint();
  if (!canRender3D() || !ready) return null;
  return (
    <div aria-hidden className="pointer-events-none fixed inset-0 -z-[2]">
      <Suspense fallback={null}>
        <BackgroundScene dark={theme === "dark"} />
      </Suspense>
    </div>
  );
}
