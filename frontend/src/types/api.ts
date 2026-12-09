/** Shapes returned by the FastAPI backend. Kept in sync with backend/app/schemas. */

export type ComponentStatus = "ok" | "error" | "not_configured";

export interface ComponentHealth {
  status: ComponentStatus;
  required: boolean;
  latency_ms: number | null;
  detail: string | null;
}

export interface LivenessResponse {
  status: "ok";
  service: string;
  version: string;
  environment: string;
}

export interface ReadinessResponse {
  status: "ready" | "degraded" | "not_ready";
  components: Record<string, ComponentHealth>;
}

/** Every backend error uses this envelope (see backend/app/core/errors.py). */
export interface ApiErrorBody {
  error: {
    code: string;
    message: string;
    details?: unknown;
    request_id?: string;
  };
}
