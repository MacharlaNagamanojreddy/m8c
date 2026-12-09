import type { WorkflowType } from "../types/api";
import { api, toApiError } from "./api";

export interface WorkflowTemplate {
  key: string;
  title: string;
  description: string;
  workflow_type: WorkflowType;
  request_hint: string;
  uses_approval: boolean;
}

export async function listTemplates(): Promise<WorkflowTemplate[]> {
  try {
    return (await api.get<WorkflowTemplate[]>("/workflow-templates")).data;
  } catch (error) {
    throw toApiError(error);
  }
}
