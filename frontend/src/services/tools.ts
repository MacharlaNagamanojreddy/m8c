import type { ToolInfo } from "../types/api";
import { api, toApiError } from "./api";

export async function listTools(): Promise<ToolInfo[]> {
  try {
    return (await api.get<ToolInfo[]>("/tools")).data;
  } catch (error) {
    throw toApiError(error);
  }
}
