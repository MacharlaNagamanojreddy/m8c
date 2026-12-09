import axios, { AxiosError } from "axios";

import type { ApiErrorBody } from "../types/api";

/** Single HTTP client. Auth headers and token refresh attach here in Milestone 2. */
export const api = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL ?? "/api/v1",
  timeout: 15_000,
  headers: { "Content-Type": "application/json" },
});

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number | null,
    readonly code: string,
    readonly requestId?: string,
    // Readiness answers 503 with a useful body; callers may want it.
    readonly data?: unknown,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

/** Normalise any failure (network, timeout, backend envelope) into an ApiError. */
export function toApiError(error: unknown): ApiError {
  if (error instanceof ApiError) return error;
  if (axios.isAxiosError(error)) {
    const err = error as AxiosError<ApiErrorBody>;
    const body = err.response?.data?.error;
    if (body) {
      return new ApiError(body.message, err.response!.status, body.code, body.request_id, err.response!.data);
    }
    if (err.response) {
      return new ApiError(err.message, err.response.status, "http_error", undefined, err.response.data);
    }
    return new ApiError("Cannot reach the server. Check that the backend is running.", null, "network_error");
  }
  return new ApiError(error instanceof Error ? error.message : "Unknown error", null, "unknown");
}
