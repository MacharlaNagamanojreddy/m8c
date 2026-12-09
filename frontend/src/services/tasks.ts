import type { Page, Task, TaskPriority, TaskSort, TaskStatus } from "../types/api";
import { api, toApiError } from "./api";

export interface TaskQuery {
  status?: TaskStatus[];
  priority?: TaskPriority[];
  q?: string;
  sort?: TaskSort;
  limit?: number;
  offset?: number;
}

export interface TaskInput {
  title: string;
  description: string | null;
  priority: TaskPriority;
  status: TaskStatus;
  due_at: string | null;
}

async function call<T>(promise: Promise<{ data: T }>): Promise<T> {
  try {
    return (await promise).data;
  } catch (error) {
    throw toApiError(error);
  }
}

export const listTasks = (query: TaskQuery) =>
  // Repeat list params (status=a&status=b), which is what FastAPI expects.
  call(api.get<Page<Task>>("/tasks", { params: query, paramsSerializer: { indexes: null } }));
export const createTask = (input: TaskInput) => call(api.post<Task>("/tasks", input));
export const updateTask = (id: string, patch: Partial<TaskInput>) => call(api.patch<Task>(`/tasks/${id}`, patch));
export const deleteTask = (id: string) => call(api.delete<void>(`/tasks/${id}`));
