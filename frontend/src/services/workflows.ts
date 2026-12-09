import type { Page, Workflow, WorkflowEvent, WorkflowStatus, WorkflowSummary, WorkflowType } from "../types/api";
import { api, toApiError } from "./api";

export interface WorkflowQuery {
  status?: WorkflowStatus[];
  workflow_type?: WorkflowType[];
  q?: string;
  limit?: number;
  offset?: number;
}

export interface WorkflowInput {
  request: string;
  title?: string | null;
  workflow_type: WorkflowType;
}

async function call<T>(promise: Promise<{ data: T }>): Promise<T> {
  try {
    return (await promise).data;
  } catch (error) {
    throw toApiError(error);
  }
}

export const listWorkflows = (query: WorkflowQuery) =>
  call(api.get<Page<WorkflowSummary>>("/workflows", { params: query, paramsSerializer: { indexes: null } }));
export const getWorkflow = (id: string) => call(api.get<Workflow>(`/workflows/${id}`));
export const createWorkflow = (input: WorkflowInput) => call(api.post<Workflow>("/workflows", input));
export const cancelWorkflow = (id: string) => call(api.post<Workflow>(`/workflows/${id}/cancel`));
export const executeWorkflow = (id: string) => call(api.post<Workflow>(`/workflows/${id}/execute`, undefined, { timeout: 150_000 }));
export const recoverWorkflow = (id: string) => call(api.post<Workflow>(`/workflows/${id}/recover`, undefined, { timeout: 150_000 }));
export const listWorkflowEvents = (id: string, afterId = 0) =>
  call(api.get<WorkflowEvent[]>(`/workflows/${id}/events`, { params: { after_id: afterId } }));

/** Planning calls a language model and can take a while, so it gets a longer timeout. */
export const planWorkflow = (id: string) => call(api.post<Workflow>(`/workflows/${id}/plan`, undefined, { timeout: 150_000 }));
