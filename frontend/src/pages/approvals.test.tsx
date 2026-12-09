import { fireEvent, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { api } from "../services/api";
import { renderApp, TEST_USER } from "../test/render";

const APPROVAL = {
  id: "a1", workflow_id: "w1", step_id: "s1", action: "send_email", title: "Approve: send_email",
  reason: "Sends an email.", payload: { arguments: { to: ["x@example.com"] } }, status: "pending",
  created_at: "2026-12-09T10:00:00Z", expires_at: null, decided_at: null, decision_note: null,
};

describe("Approval Center", () => {
  beforeEach(() => {
    localStorage.clear();
    vi.spyOn(api, "get").mockImplementation(async (url: string) => ({ data: url === "/auth/me" ? TEST_USER : [APPROVAL] }) as never);
  });
  afterEach(() => vi.restoreAllMocks());

  it("asks for confirmation and shows an honest failure outcome", async () => {
    const post = vi.spyOn(api, "post").mockImplementation(async (url: string) =>
      (url.endsWith("/decision") ? { data: APPROVAL } : { data: { status: "failed", error: "No email provider is configured, so nothing was sent." } }) as never);
    renderApp("/approvals", { signedIn: true });
    fireEvent.click(await screen.findByRole("button", { name: /Approve and resume/ }));
    expect(post).not.toHaveBeenCalled(); // nothing happens before confirming
    fireEvent.click(await screen.findByRole("button", { name: "Approve and run" }));
    await waitFor(() => expect(screen.getByText(/nothing was sent/)).toBeTruthy());
    expect(post).toHaveBeenCalledTimes(2);
  });
});
