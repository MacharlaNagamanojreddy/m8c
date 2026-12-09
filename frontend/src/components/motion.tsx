import { animate, motion, useMotionValue, useReducedMotion, useSpring, type HTMLMotionProps } from "motion/react";
import { useEffect, useRef, useState, type ReactNode } from "react";

import { cn } from "./cn";

const EASE = [0.2, 0.8, 0.2, 1] as const;

/** A panel that tilts in 3D toward the pointer and catches a moving highlight. */
export function TiltCard({
  children,
  className,
  max = 7,
  ...rest
}: { children: ReactNode; className?: string; max?: number } & Omit<HTMLMotionProps<"div">, "children">) {
  const reduced = useReducedMotion();
  const ref = useRef<HTMLDivElement>(null);
  const rx = useSpring(useMotionValue(0), { stiffness: 220, damping: 20 });
  const ry = useSpring(useMotionValue(0), { stiffness: 220, damping: 20 });

  function onMove(e: React.PointerEvent<HTMLDivElement>) {
    const el = ref.current;
    if (!el || reduced || e.pointerType === "touch") return;
    const r = el.getBoundingClientRect();
    const nx = (e.clientX - r.left) / r.width;
    const ny = (e.clientY - r.top) / r.height;
    ry.set((nx - 0.5) * max * 2);
    rx.set(-(ny - 0.5) * max * 2);
    el.style.setProperty("--mx", `${nx * 100}%`);
    el.style.setProperty("--my", `${ny * 100}%`);
  }
  function onLeave() {
    rx.set(0);
    ry.set(0);
  }

  return (
    <motion.div
      ref={ref}
      onPointerMove={onMove}
      onPointerLeave={onLeave}
      style={{ rotateX: rx, rotateY: ry, transformPerspective: 1000, transformStyle: "preserve-3d" }}
      whileHover={reduced ? undefined : { y: -4, scale: 1.012 }}
      transition={{ type: "spring", stiffness: 300, damping: 24 }}
      className={cn("tilt relative", className)}
      {...rest}
    >
      {children}
      <span aria-hidden className="glare" />
    </motion.div>
  );
}

/** Children rise in one after another. */
export function Stagger({ children, className, delay = 0, as = "div" }: { children: ReactNode; className?: string; delay?: number; as?: "div" | "ul" | "ol" }) {
  const Tag = motion[as];
  return (
    <Tag
      className={className}
      initial="hidden"
      animate="show"
      variants={{ hidden: {}, show: { transition: { staggerChildren: 0.07, delayChildren: delay } } }}
    >
      {children}
    </Tag>
  );
}

export function StaggerItem({ children, className, as = "div" }: { children: ReactNode; className?: string; as?: "div" | "li" }) {
  const Tag = motion[as];
  return (
    <Tag
      className={className}
      variants={{
        hidden: { opacity: 0, y: 22, filter: "blur(8px)" },
        show: { opacity: 1, y: 0, filter: "blur(0px)", transition: { duration: 0.55, ease: EASE } },
      }}
    >
      {children}
    </Tag>
  );
}

/** Fades and lifts a whole route in. Keyed by pathname at the call site. */
export function PageTransition({ children, className }: { children: ReactNode; className?: string }) {
  return (
    <motion.main
      className={className}
      initial={{ opacity: 0, y: 18, filter: "blur(10px)" }}
      animate={{ opacity: 1, y: 0, filter: "blur(0px)" }}
      transition={{ duration: 0.5, ease: EASE }}
    >
      {children}
    </motion.main>
  );
}

/** A number that counts up to its value. The real value is always in the accessible name. */
export function CountUp({ value, className }: { value: number; className?: string }) {
  const reduced = useReducedMotion();
  const [shown, setShown] = useState(reduced ? value : 0);
  useEffect(() => {
    if (reduced) {
      setShown(value);
      return;
    }
    const controls = animate(0, value, { duration: 1.1, ease: EASE, onUpdate: (v) => setShown(Math.round(v)) });
    // Frames can be throttled (background tab, busy GPU); a timer guarantees the final value.
    const settle = setTimeout(() => setShown(value), 1500);
    return () => {
      controls.stop();
      clearTimeout(settle);
    };
  }, [value, reduced]);
  return (
    <span className={className} aria-label={String(value)}>
      <span aria-hidden>{shown}</span>
    </span>
  );
}
