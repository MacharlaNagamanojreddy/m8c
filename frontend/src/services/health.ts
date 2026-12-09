import type { LivenessResponse, ReadinessResponse } from "../types/api";
import { api, toApiError } from "./api";

export async function getLiveness(): Promise<LivenessResponse> {
  const { data } = await api.get<LivenessResponse>("/health");
  return data;
}

/** Readiness answers 503 when a required dependency is down; that is still a valid report. */
export async function getReadiness(): Promise<ReadinessResponse> {
  try {
    const { data } = await api.get<ReadinessResponse>("/health/ready");
    return data;
  } catch (error) {
    const apiError = toApiError(error);
    const body = apiError.data as ReadinessResponse | undefined;
    if (apiError.status === 503 && body?.components) return body;
    throw apiError;
  }
}
