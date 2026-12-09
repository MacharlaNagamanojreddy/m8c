import { fireEvent, screen, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { api } from "../services/api";
import { renderApp, TEST_USER } from "../test/render";
import type { ToolInfo } from "../types/api";

function tool(overrides: Partial<ToolInfo>): ToolInfo {
  return {
    name: "list_tasks",
    description: "List the user's tasks, optionally filtered.",
    permission: "tasks:read",
    side_effect: "none",
    requires_approval: false,
    approval_reason: null,
    provider: null,
    workflow_types: ["general", "task_management"],
    input_schema: { type: "object", properties: { query: { type: "string", maxLength: 200 } }, required: [] },
    available: true,
    unavailable_reason: null,
    ...overrides,
  };
}

const TOOLS: ToolInfo[] = [
  tool({}),
  tool({
    name: "send_email",
    description: "Send an email through the configured provider.",
    permission: "email:send",
    side_effect: "external_write",
    requires_approval: true,
    approval_reason: "Sends an email to external recipients.",
    provider: "email",
    available: false,
    unavailable_reason: "No email provider is configured, so nothing can be sent.",
    workflow_types: ["email_draft", "general"],
    input_schema: { type: "object", required: ["subject"], properties: { subject: { type: "string", minLength: 1, maxLength: 200 } } },
  }),
];

beforeEach(() => {
  localStorage.clear();
  vi.spyOn(api, "get").mockImplementation(async (url: string) => {
    if (url === "/auth/me") return { data: TEST_USER };
    if (url === "/tools") return { data: TOOLS };
    throw new Error(`unexpected GET ${url}`);
  });
});
afterEach(() => vi.restoreAllMocks());

describe("Tools page", () => {
  it("shows approval rules and why a tool is unavailable", async () => {
    renderApp("/tools", { signedIn: true });
    const send = (await screen.findByRole("heading", { name: "send_email" })).closest("li")!;
    expect(within(send).getByText(/Needs your approval/)).toBeInTheDocument();
    expect(within(send).getByText("Unavailable")).toBeInTheDocument();
    expect(within(send).getByText(/No email provider is configured/)).toBeInTheDocument();

    const list = screen.getByRole("heading", { name: "list_tasks" }).closest("li")!;
    expect(within(list).getByText(/Runs without approval/)).toBeInTheDocument();
    expect(within(list).getByText("Available")).toBeInTheDocument();
  });

  it("filters to tools that need approval", async () => {
    renderApp("/tools", { signedIn: true });
    await screen.findByRole("heading", { name: "list_tasks" });
    fireEvent.click(screen.getByRole("tab", { name: /need approval/i }));
    expect(screen.queryByRole("heading", { name: "list_tasks" })).not.toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "send_email" })).toBeInTheDocument();
  });

  it("lists a tool's arguments with their rules", async () => {
    renderApp("/tools", { signedIn: true });
    const send = (await screen.findByRole("heading", { name: "send_email" })).closest("li")!;
    const table = within(send).getByRole("table", { hidden: true });
    expect(within(table).getByText("subject")).toBeInTheDocument();
    expect(within(table).getByText("1–200 characters")).toBeInTheDocument();
  });
});
