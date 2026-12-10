import { fireEvent, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { api } from "../services/api";
import { renderApp, TEST_USER } from "../test/render";
import type { AuditEntry, Page, User } from "../types/api";

const admin: User = { ...TEST_USER, role: "admin" };
const viewer: User = { ...TEST_USER, role: "viewer" };
const other: User = {
  ...TEST_USER,
  id: "8b2b6f0e-0000-4000-8000-000000000002",
  email: "bob@example.com",
  full_name: "Bob Stone",
};

const pageOf = <T,>(items: T[]): Page<T> => ({
  items,
  total: items.length,
  limit: 20,
  offset: 0,
});
const entry: AuditEntry = {
  id: "e1",
  created_at: "2026-12-09T10:00:00Z",
  action: "admin.user_updated",
  user_id: admin.id,
  user_email: "ada@example.com",
  entity_type: "user",
  entity_id: other.id,
  details: { changes: { role: { from: "user", to: "viewer" } } },
  ip_address: null,
};

function mockApi(me: User) {
  vi.spyOn(api, "get").mockImplementation(async (url: string) => {
    if (url === "/auth/me") return { data: me };
    if (url === "/admin/tools")
      return {
        data: [
          {
            name: "send_email",
            description: "Send an email",
            enabled: true,
            locked_reason: null,
          },
          {
            name: "request_human_approval",
            description: "Ask a person",
            enabled: true,
            locked_reason: "This is a safety control.",
          },
        ],
      };
    if (url === "/admin/users") return { data: pageOf([admin, other]) };
    if (url === "/admin/audit-log") return { data: pageOf([entry]) };
    if (url === "/tasks" || url === "/workflows") return { data: pageOf([]) };
    throw new Error(`unexpected GET ${url}`);
  });
}

beforeEach(() => localStorage.clear());
afterEach(() => vi.restoreAllMocks());

describe("Admin page", () => {
  it("shows the page and the nav link to administrators", async () => {
    mockApi(admin);
    renderApp("/admin", { signedIn: true });
    expect(await screen.findByText("Bob Stone")).toBeInTheDocument();
    expect(screen.getByText("admin.user_updated")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Admin" })).toBeInTheDocument();
  });

  it("changes an account's role through the API, but never your own", async () => {
    mockApi(admin);
    const patch = vi
      .spyOn(api, "patch")
      .mockResolvedValue({ data: { ...other, role: "viewer" } });
    renderApp("/admin", { signedIn: true });
    await screen.findByText("Bob Stone");
    expect(screen.getByLabelText(`Role for ${admin.email}`)).toBeDisabled();
    expect(
      screen.getByRole("button", { name: `Deactivate ${admin.email}` }),
    ).toBeDisabled();
    fireEvent.change(screen.getByLabelText(`Role for ${other.email}`), {
      target: { value: "viewer" },
    });
    await waitFor(() =>
      expect(patch).toHaveBeenCalledWith(`/admin/users/${other.id}`, {
        role: "viewer",
      }),
    );
  });

  it("switches a tool off, and keeps safety controls locked", async () => {
    mockApi(admin);
    const patch = vi.spyOn(api, "patch").mockResolvedValue({ data: {} });
    renderApp("/admin", { signedIn: true });
    expect(
      await screen.findByRole("button", {
        name: "Switch off request_human_approval",
      }),
    ).toBeDisabled();
    fireEvent.click(
      screen.getByRole("button", { name: "Switch off send_email" }),
    );
    await waitFor(() =>
      expect(patch).toHaveBeenCalledWith("/admin/tools/send_email", {
        enabled: false,
      }),
    );
  });

  it("hides the page and its nav link from everyone else", async () => {
    mockApi(TEST_USER);
    renderApp("/admin", { signedIn: true });
    expect(
      await screen.findByRole("heading", { name: /not found/i }),
    ).toBeInTheDocument();
    expect(
      screen.queryByRole("link", { name: "Admin" }),
    ).not.toBeInTheDocument();
    expect(screen.queryByText("Bob Stone")).not.toBeInTheDocument();
  });
});

describe("Read-only (viewer) account", () => {
  it("shows a notice and disables the controls that change data", async () => {
    mockApi(viewer);
    renderApp("/tasks", { signedIn: true });
    expect(await screen.findByText(/Read-only account/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /New task/ })).toBeDisabled();
    expect(
      screen.queryByRole("link", { name: "Admin" }),
    ).not.toBeInTheDocument();
  });

  it("leaves everything enabled for a normal user", async () => {
    mockApi(TEST_USER);
    renderApp("/tasks", { signedIn: true });
    await screen.findByRole("button", { name: /New task/ });
    expect(screen.getByRole("button", { name: /New task/ })).toBeEnabled();
    expect(screen.queryByText(/Read-only account/)).not.toBeInTheDocument();
  });
});
