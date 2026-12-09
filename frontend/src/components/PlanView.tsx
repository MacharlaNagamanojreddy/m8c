import { Bot, ChevronDown, HelpCircle, Lightbulb, Lock, Search, ShieldCheck } from "lucide-react";
import type { LucideIcon } from "lucide-react";

import { Stagger, StaggerItem } from "./motion";
import { Badge } from "./ui";
import { STEP_STATUS } from "../lib/labels";
import type { AgentRole, ExecutionPlan, WorkflowStep } from "../types/api";

const AGENT: Record<AgentRole, { label: string; icon: LucideIcon }> = {
  planner: { label: "Planner", icon: Lightbulb },
  research: { label: "Research", icon: Search },
  execution: { label: "Execution", icon: Bot },
  reviewer: { label: "Reviewer", icon: ShieldCheck },
};

function Notes({ icon: Icon, title, items, tone }: { icon: LucideIcon; title: string; items: string[]; tone: "info" | "warning" }) {
  if (items.length === 0) return null;
  return (
    <div className={`rounded-2xl border px-4 py-3 text-sm ${tone === "info" ? "border-info/25 bg-info/8" : "border-warning/30 bg-warning/8"}`}>
      <p className={`flex items-center gap-2 text-xs font-semibold uppercase tracking-wider ${tone === "info" ? "text-info" : "text-warning"}`}>
        <Icon className="size-3.5" aria-hidden /> {title}
      </p>
      <ul className="mt-2 list-disc space-y-1 pl-5 text-ink-muted">
        {items.map((item) => (
          <li key={item}>{item}</li>
        ))}
      </ul>
    </div>
  );
}

/** A proposed plan: objective, assumptions, and the ordered steps with their approval gates. */
export default function PlanView({ plan, steps }: { plan: ExecutionPlan | null; steps: WorkflowStep[] }) {
  return (
    <div>
      {plan && (
        <div className="space-y-3 border-b border-line px-6 py-5">
          <p className="text-sm leading-relaxed">
            <span className="font-semibold">Objective. </span>
            {plan.objective}
          </p>
          <div className="flex flex-wrap items-center gap-2">
            <Badge tone="info">{steps.length} steps</Badge>
            {plan.approvals_required > 0 ? (
              <Badge tone="warning">
                {plan.approvals_required} need{plan.approvals_required === 1 ? "s" : ""} your approval
              </Badge>
            ) : (
              <Badge tone="success">No approvals needed</Badge>
            )}
            <span className="text-xs text-ink-muted">
              Proposed by {plan.model}.{steps.every((s) => s.status === "pending") ? " Nothing has run." : ""}
            </span>
          </div>
          <Notes icon={Lightbulb} title="Assumptions" items={plan.assumptions} tone="info" />
          <Notes icon={HelpCircle} title="Open questions" items={plan.open_questions} tone="warning" />
        </div>
      )}

      <Stagger as="ol" className="divide-y divide-line">
        {steps.map((step) => {
          const agent = AGENT[step.agent];
          const Icon = agent.icon;
          return (
            <StaggerItem as="li" key={step.id} className="row px-6 py-4">
              <div className="flex items-start gap-3.5">
                <span className="btn-primary grid size-7 shrink-0 place-items-center rounded-full text-xs font-semibold">{step.position + 1}</span>
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-x-2.5 gap-y-1">
                    <p className="text-sm font-semibold">{step.name}</p>
                    {step.requires_approval && (
                      <span className="inline-flex items-center gap-1 rounded-full border border-warning/30 bg-warning/10 px-2 py-0.5 text-[11px] font-medium text-warning">
                        <Lock className="size-3" aria-hidden /> Needs your approval
                      </span>
                    )}
                  </div>
                  <p className="mt-0.5 flex flex-wrap items-center gap-x-2 text-xs text-ink-muted">
                    <span className="inline-flex items-center gap-1">
                      <Icon className="size-3" aria-hidden /> {agent.label} agent
                    </span>
                    {step.tool_name && <span className="font-mono">{step.tool_name}</span>}
                    {step.depends_on.length > 0 && <span>after step {step.depends_on.map((d) => d + 1).join(", ")}</span>}
                  </p>
                  {step.error && <p className="mt-1 text-xs text-danger">{step.error}</p>}
                  {(step.instructions || step.rationale) && (
                    <details className="group mt-2">
                      <summary className="flex cursor-pointer list-none items-center gap-1 text-xs font-medium text-link hover:underline [&::-webkit-details-marker]:hidden">
                        <ChevronDown className="size-3.5 transition-transform group-open:rotate-180" aria-hidden /> Details
                      </summary>
                      <dl className="mt-2 space-y-2 text-xs text-ink-muted">
                        {step.instructions && (
                          <div>
                            <dt className="font-semibold text-ink">What it will do</dt>
                            <dd>{step.instructions}</dd>
                          </div>
                        )}
                        {step.rationale && (
                          <div>
                            <dt className="font-semibold text-ink">Why</dt>
                            <dd>{step.rationale}</dd>
                          </div>
                        )}
                      </dl>
                    </details>
                  )}
                </div>
                <Badge tone={STEP_STATUS[step.status].tone}>{STEP_STATUS[step.status].label}</Badge>
              </div>
            </StaggerItem>
          );
        })}
      </Stagger>
    </div>
  );
}
