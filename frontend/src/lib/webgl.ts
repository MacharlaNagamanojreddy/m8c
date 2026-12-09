let cached: boolean | null = null;

/** True when WebGL is usable and the user has not asked for reduced motion. Cached. */
export function canRender3D(): boolean {
  if (cached !== null) return cached;
  try {
    if (typeof window === "undefined") return (cached = false);
    if (window.matchMedia?.("(prefers-reduced-motion: reduce)").matches) return (cached = false);
    const canvas = document.createElement("canvas");
    const gl = canvas.getContext("webgl2") ?? canvas.getContext("webgl");
    cached = !!gl;
  } catch {
    cached = false;
  }
  return cached;
}
