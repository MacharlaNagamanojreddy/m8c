import type { AdminTool, AuditEntry, Page, User, UserRole } from "../types/api";
import { api, toApiError } from "./api";

async function call<T>(promise: Promise<{ data: T }>): Promise<T> {
  try {
    return (await promise).data;
  } catch (error) {
    throw toApiError(error);
  }
}

export const listUsers = (params: {
  q?: string;
  limit?: number;
  offset?: number;
}) => call(api.get<Page<User>>("/admin/users", { params }));
export const updateUser = (
  id: string,
  patch: { role?: UserRole; is_active?: boolean },
) => call(api.patch<User>(`/admin/users/${id}`, patch));
export const listAuditLog = (params: {
  action?: string;
  limit?: number;
  offset?: number;
}) => call(api.get<Page<AuditEntry>>("/admin/audit-log", { params }));
export const listToolSwitches = () =>
  call(api.get<AdminTool[]>("/admin/tools"));
export const setToolSwitch = (name: string, enabled: boolean) =>
  call(api.patch<AdminTool>(`/admin/tools/${name}`, { enabled }));
