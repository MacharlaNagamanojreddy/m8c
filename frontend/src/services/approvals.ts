import type { Workflow } from "../types/api";
import { api, toApiError } from "./api";

export interface Approval {
  id: string;
  workflow_id: string;
  step_id: string | null;
  action: string;
  title: string;
  reason: string;
  payload: Record<string, unknown>;
  status: "pending" | "approved" | "rejected" | "expired" | "cancelled";
  created_at: string;
  expires_at: string | null;
  decided_at: string | null;
  decision_note: string | null;
}

async function call<T>(run: Promise<{ data: T }>): Promise<T> {
  try { return (await run).data; } catch (error) { throw toApiError(error); }
}

export const listApprovals = () => call(api.get<Approval[]>("/approvals"));
export const decideApproval = (id: string, decision: "approve" | "reject") =>
  call(api.post<Approval>(`/approvals/${id}/decision`, { decision }));
export const resumeApproval = (id: string) => call(api.post<Workflow>(`/approvals/${id}/resume`, undefined, { timeout: 150_000 }));
