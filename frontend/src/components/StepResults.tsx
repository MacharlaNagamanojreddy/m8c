import { CheckCircle2, ShieldAlert, XCircle } from "lucide-react";

import { Badge } from "./ui";
import type { WorkflowStep } from "../types/api";

type Obj = Record<string, unknown>;
const isObj = (v: unknown): v is Obj => typeof v === "object" && v !== null && !Array.isArray(v);

function Review({ analysis }: { analysis: Obj }) {
  const verdict = String(analysis.verdict ?? "");
  const tone = verdict === "pass" ? "success" : verdict === "fail" ? "danger" : "warning";
  const Icon = verdict === "pass" ? CheckCircle2 : verdict === "fail" ? XCircle : ShieldAlert;
  const issues = Array.isArray(analysis.issues) ? (analysis.issues as string[]) : [];
  return (
    <div className="space-y-2">
      <Badge tone={tone}>
        <Icon className="mr-1 size-3" aria-hidden /> Review: {verdict.replace("_", " ")}
      </Badge>
      <p className="text-sm text-ink-muted">{String(analysis.summary ?? "")}</p>
      {issues.length > 0 && (
        <ul className="list-disc space-y-1 pl-5 text-sm text-ink-muted">
          {issues.map((i) => (
            <li key={i}>{i}</li>
          ))}
        </ul>
      )}
    </div>
  );
}

/** Renders what each step actually produced; unknown shapes fall back to raw JSON. */
export default function StepResults({ steps }: { steps: WorkflowStep[] }) {
  const done = steps.filter((s) => s.output);
  if (done.length === 0) return <p className="px-6 py-5 text-sm text-ink-muted">No step has produced output yet.</p>;
  return (
    <ul className="divide-y divide-line">
      {done.map((s) => {
        const out = s.output as Obj;
        const analysis = isObj(out.analysis) ? out.analysis : null;
        return (
          <li key={s.id} className="space-y-2 px-6 py-4">
            <p className="text-sm font-medium">{s.name}</p>
            {analysis && out.agent === "reviewer" ? (
              <Review analysis={analysis} />
            ) : analysis ? (
              <p className="text-sm text-ink-muted">{String(analysis.summary ?? "")}</p>
            ) : (
              <pre className="max-h-56 overflow-auto rounded-xl bg-glass p-3 text-xs leading-relaxed text-ink-muted">{JSON.stringify(out, null, 2)}</pre>
            )}
          </li>
        );
      })}
    </ul>
  );
}
