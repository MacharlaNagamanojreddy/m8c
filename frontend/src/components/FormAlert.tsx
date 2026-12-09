import { AlertCircle, Info } from "lucide-react";
import type { ReactNode } from "react";

import { cn } from "./cn";

export default function FormAlert({ tone = "error", children }: { tone?: "error" | "info"; children: ReactNode }) {
  const Icon = tone === "error" ? AlertCircle : Info;
  return (
    <div
      role={tone === "error" ? "alert" : "status"}
      className={cn(
        "mb-5 flex gap-2.5 rounded-2xl border px-3.5 py-3 text-sm backdrop-blur-md",
        tone === "error" ? "border-danger/30 bg-danger/10 text-danger" : "border-info/30 bg-info/10 text-info",
      )}
    >
      <Icon className="mt-0.5 size-4 shrink-0" aria-hidden />
      <div>{children}</div>
    </div>
  );
}
