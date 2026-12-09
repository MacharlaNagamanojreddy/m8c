import { Construction } from "lucide-react";

import { Badge, Card, PageHeader } from "../components/ui";
import type { NavItem } from "../navigation";

/** Honest placeholder for a page whose milestone has not been built yet. */
export default function PlannedPage({ item }: { item: NavItem }) {
  return (
    <>
      <PageHeader title={item.label} description={item.description} />
      <Card className="flex flex-col items-center px-6 py-16 text-center">
        <span className="flex size-11 items-center justify-center rounded-full bg-gray-100 text-gray-500">
          <Construction className="size-5" aria-hidden />
        </span>
        <p className="mt-4 text-sm font-semibold">Not built yet</p>
        <p className="mt-1 max-w-sm text-sm text-ink-muted">This page is delivered in a later milestone. Nothing here is simulated.</p>
        <div className="mt-4">
          <Badge tone="info">Milestone {item.milestone}</Badge>
        </div>
      </Card>
    </>
  );
}
