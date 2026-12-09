import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi, type MockInstance } from "vitest";

import { api } from "../services/api";
import { renderApp, TEST_USER } from "../test/render";
import type { Page, Task } from "../types/api";

function task(overrides: Partial<Task>): Task {
  return {
    id: crypto.randomUUID(),
    title: "Task",
    description: null,
    priority: "medium",
    status: "todo",
    due_at: null,
    completed_at: null,
    workflow_id: null,
    created_at: "2026-12-01T10:00:00Z",
    updated_at: "2026-12-01T10:00:00Z",
    ...overrides,
  };
}

const page = (items: Task[]): Page<Task> => ({ items, total: items.length, limit: 20, offset: 0 });

let tasks: Task[];
let getSpy: MockInstance<typeof api.get>;

beforeEach(() => {
  localStorage.clear();
  tasks = [
    task({ title: "Email vendor", priority: "high", due_at: "2020-01-01T10:00:00Z" }),
    task({ title: "Book venue", priority: "low" }),
  ];
  getSpy = vi.spyOn(api, "get").mockImplementation(async (url: string) => {
    if (url === "/auth/me") return { data: TEST_USER };
    if (url === "/tasks") return { data: page(tasks) };
    throw new Error(`unexpected GET ${url}`);
  });
});
afterEach(() => vi.restoreAllMocks());

describe("Tasks page", () => {
  it("lists open tasks and flags overdue ones", async () => {
    renderApp("/tasks", { signedIn: true });
    expect(await screen.findByText("Email vendor")).toBeInTheDocument();
    expect(screen.getByText("Book venue")).toBeInTheDocument();
    expect(screen.getByText(/Overdue/)).toBeInTheDocument();
    const [, config] = getSpy.mock.calls.find((call) => call[0] === "/tasks")!;
    expect((config as { params: { status: string[] } }).params.status).toEqual(["todo", "in_progress"]);
  });

  it("creates a task through the dialog", async () => {
    const post = vi.spyOn(api, "post").mockImplementation(async (_url, body) => {
      const created = task(body as Partial<Task>);
      tasks = [created, ...tasks];
      return { data: created };
    });
    renderApp("/tasks", { signedIn: true });
    await screen.findByText("Email vendor");

    fireEvent.click(screen.getByRole("button", { name: /new task/i }));
    const dialog = await screen.findByRole("dialog", { name: "New task" });
    fireEvent.change(within(dialog).getByLabelText("Title"), { target: { value: "Call the bank" } });
    fireEvent.change(within(dialog).getByLabelText("Priority"), { target: { value: "urgent" } });
    fireEvent.click(within(dialog).getByRole("button", { name: "Create task" }));

    expect(await screen.findByText("Call the bank")).toBeInTheDocument();
    expect(post).toHaveBeenCalledWith("/tasks", expect.objectContaining({ title: "Call the bank", priority: "urgent", due_at: null }));
  });

  it("requires a title before calling the API", async () => {
    const post = vi.spyOn(api, "post");
    renderApp("/tasks", { signedIn: true });
    await screen.findByText("Email vendor");
    fireEvent.click(screen.getByRole("button", { name: /new task/i }));
    const dialog = await screen.findByRole("dialog", { name: "New task" });
    fireEvent.click(within(dialog).getByRole("button", { name: "Create task" }));
    expect(await within(dialog).findByText("Give the task a title.")).toBeInTheDocument();
    expect(post).not.toHaveBeenCalled();
  });

  it("marks a task done from its checkbox", async () => {
    const patch = vi.spyOn(api, "patch").mockResolvedValue({ data: {} });
    renderApp("/tasks", { signedIn: true });
    fireEvent.click(await screen.findByRole("checkbox", { name: 'Mark "Email vendor" as done' }));
    await waitFor(() => expect(patch).toHaveBeenCalledWith(`/tasks/${tasks[0].id}`, { status: "done" }));
  });

  it("deletes only after confirmation", async () => {
    const targetId = tasks[0].id;
    const del = vi.spyOn(api, "delete").mockImplementation(async () => {
      tasks = tasks.slice(1);
      return { data: undefined };
    });
    renderApp("/tasks", { signedIn: true });
    fireEvent.click(await screen.findByRole("button", { name: 'Delete "Email vendor"' }));
    const dialog = await screen.findByRole("dialog", { name: "Delete this task?" });
    expect(del).not.toHaveBeenCalled();

    fireEvent.click(within(dialog).getByRole("button", { name: "Delete task" }));
    await waitFor(() => expect(screen.queryByText("Email vendor")).not.toBeInTheDocument());
    expect(del).toHaveBeenCalledWith(`/tasks/${targetId}`);
  });

  it("shows an empty state", async () => {
    tasks = [];
    renderApp("/tasks", { signedIn: true });
    expect(await screen.findByText("No open tasks")).toBeInTheDocument();
  });
});
