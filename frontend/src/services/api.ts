import axios, { AxiosError } from "axios";

import type { ApiErrorBody, ValidationIssue } from "../types/api";
import { tokenStore } from "./tokenStore";

export const api = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL ?? "/api/v1",
  timeout: 15_000,
  headers: { "Content-Type": "application/json" },
});

api.interceptors.request.use((config) => {
  const token = tokenStore.get();
  if (token) config.headers.set("Authorization", `Bearer ${token}`);
  return config;
});

/** Fired when an authenticated request is refused, so the app can return to sign-in. */
export const SESSION_EXPIRED_EVENT = "aba:session-expired";

api.interceptors.response.use(undefined, (error: unknown) => {
  if (axios.isAxiosError(error) && error.response?.status === 401) {
    const url = error.config?.url ?? "";
    // A wrong password on /auth/login is a form error, not an expired session.
    if (!url.startsWith("/auth/login") && !url.startsWith("/auth/register") && tokenStore.get()) {
      tokenStore.clear();
      window.dispatchEvent(new Event(SESSION_EXPIRED_EVENT));
    }
  }
  return Promise.reject(error);
});

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number | null,
    readonly code: string,
    readonly requestId?: string,
    // Readiness answers 503 with a useful body; validation errors carry field details.
    readonly data?: unknown,
  ) {
    super(message);
    this.name = "ApiError";
  }

  /** Field-level messages from a 422, keyed by field name. */
  fieldErrors(): Record<string, string> {
    const details = (this.data as ApiErrorBody | undefined)?.error?.details;
    if (this.code !== "validation_error" || !Array.isArray(details)) return {};
    const out: Record<string, string> = {};
    for (const issue of details as ValidationIssue[]) {
      const field = String(issue.loc.at(-1));
      out[field] ??= issue.msg.replace(/^Value error, /, "");
    }
    return out;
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
