import { motion } from "motion/react";

import { Hero3D } from "../components/three";
import { Badge, Card, PageHeader } from "../components/ui";
import type { NavItem } from "../navigation";

/** Honest placeholder for a page whose milestone has not been built yet. */
export default function PlannedPage({ item }: { item: NavItem }) {
  return (
    <>
      <PageHeader title={item.label} description={item.description} icon={item.icon} tone="violet" />
      <Card className="relative overflow-hidden">
        <div aria-hidden className="pointer-events-none absolute -right-20 -top-20 size-72 rounded-full bg-violet-500/25 blur-3xl" />
        <div className="relative grid items-center gap-2 md:grid-cols-2">
          <div className="p-8 sm:p-12">
            <Badge tone="info" pulse>
              Milestone {item.milestone}
            </Badge>
            <motion.h2 initial={{ opacity: 0, y: 14 }} animate={{ opacity: 1, y: 0 }} className="mt-4 text-2xl font-semibold tracking-tight">
              Not built yet
            </motion.h2>
            <p className="mt-2 max-w-sm text-sm leading-relaxed text-ink-muted">This page is delivered in a later milestone. Nothing here is simulated.</p>
          </div>
          <Hero3D className="pointer-events-none hidden h-72 md:block" />
        </div>
      </Card>
    </>
  );
}
