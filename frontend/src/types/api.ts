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

export type UserRole = "user" | "admin" | "viewer";

export interface User {
  id: string;
  email: string;
  full_name: string;
  role: UserRole;
  is_active: boolean;
  created_at: string;
  last_login_at: string | null;
  email_verified: boolean;
  /** True when this server requires verification and it has not happened: the account is read-only. */
  needs_verification: boolean;
}

export interface TokenResponse {
  access_token: string;
  token_type: "bearer";
  expires_in: number;
  user: User;
}

export interface ValidationIssue {
  loc: (string | number)[];
  msg: string;
  type: string;
}

export interface Page<T> {
  items: T[];
  total: number;
  limit: number;
  offset: number;
}

export type TaskPriority = "low" | "medium" | "high" | "urgent";
export type TaskStatus = "todo" | "in_progress" | "done" | "cancelled";
export type TaskSort = "-created_at" | "created_at" | "due_at" | "-due_at" | "priority";

export interface Task {
  id: string;
  title: string;
  description: string | null;
  priority: TaskPriority;
  status: TaskStatus;
  due_at: string | null;
  completed_at: string | null;
  workflow_id: string | null;
  created_at: string;
  updated_at: string;
}

export type WorkflowType = "general" | "email_draft" | "meeting_prep" | "research" | "task_management";
export type WorkflowStatus =
  | "draft"
  | "planning"
  | "running"
  | "awaiting_approval"
  | "completed"
  | "failed"
  | "cancelled";
export type StepStatus = "pending" | "running" | "awaiting_approval" | "completed" | "failed" | "skipped";
export type AgentRole = "planner" | "research" | "execution" | "reviewer";

export interface WorkflowSummary {
  id: string;
  title: string;
  workflow_type: WorkflowType;
  status: WorkflowStatus;
  created_at: string;
  updated_at: string;
  started_at: string | null;
  completed_at: string | null;
}

export interface WorkflowStep {
  id: string;
  position: number;
  name: string;
  description: string | null;
  agent: AgentRole;
  tool_name: string | null;
  depends_on: number[];
  instructions: string | null;
  rationale: string | null;
  requires_approval: boolean;
  status: StepStatus;
  output: Record<string, unknown> | null;
  error: string | null;
  attempts: number;
  started_at: string | null;
  completed_at: string | null;
}

export interface Workflow extends WorkflowSummary {
  request: string;
  plan: ExecutionPlan | null;
  result: Record<string, unknown> | null;
  error: string | null;
  steps: WorkflowStep[];
}

export interface WorkflowEvent {
  id: number;
  step_id: string | null;
  event_type: string;
  message: string;
  data: Record<string, unknown> | null;
  created_at: string;
}

export type ToolSideEffect = "none" | "internal_write" | "external_read" | "external_write";

export interface ToolInfo {
  name: string;
  description: string;
  permission: string;
  side_effect: ToolSideEffect;
  requires_approval: boolean;
  approval_reason: string | null;
  provider: "search" | "email" | null;
  workflow_types: string[];
  input_schema: JsonSchema;
  available: boolean;
  unavailable_reason: string | null;
}

/** The subset of JSON Schema that Pydantic emits for tool inputs. */
export interface JsonSchema {
  type?: string;
  title?: string;
  description?: string;
  format?: string;
  enum?: unknown[];
  default?: unknown;
  properties?: Record<string, JsonSchema>;
  required?: string[];
  items?: JsonSchema;
  anyOf?: JsonSchema[];
  $ref?: string;
  $defs?: Record<string, JsonSchema>;
  minLength?: number;
  maxLength?: number;
  minimum?: number;
  maximum?: number;
  minItems?: number;
  maxItems?: number;
}

/** The stored plan (backend/app/agents/plan.py ExecutionPlan). */
export interface ExecutionPlan {
  objective: string;
  workflow_type: WorkflowType;
  assumptions: string[];
  open_questions: string[];
  approvals_required: number;
  model: string;
  steps: unknown[];
}

export interface AuditEntry {
  id: string;
  created_at: string;
  action: string;
  user_id: string | null;
  user_email: string | null;
  entity_type: string | null;
  entity_id: string | null;
  details: Record<string, unknown> | null;
  ip_address: string | null;
}

export interface AdminTool {
  name: string;
  description: string;
  enabled: boolean;
  locked_reason: string | null;
}

export interface RoleCount {
  role: UserRole;
  count: number;
}

export interface UserDetail {
  user: User;
  task_count: number;
  workflow_count: number;
  pending_approvals: number;
  tasks: Task[];
  workflows: (WorkflowSummary & { request: string })[];
  activity: AuditEntry[];
}
