import { fireEvent, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { api } from "../services/api";
import { renderApp, TEST_USER } from "../test/render";

const TEMPLATES = [
  { key: "email", title: "Draft and send an email", description: "d", workflow_type: "email_draft", request_hint: "Email <name>", uses_approval: true },
];

describe("Agent Workspace", () => {
  beforeEach(() => {
    localStorage.clear();
    vi.spyOn(api, "get").mockImplementation(async (url: string) => {
      if (url === "/auth/me") return { data: TEST_USER } as never;
      if (url === "/workflow-templates") return { data: TEMPLATES } as never;
      return { data: [] } as never;
    });
  });
  afterEach(() => vi.restoreAllMocks());

  it("shows templates and surfaces the real error when planning fails", async () => {
    vi.spyOn(api, "post").mockRejectedValue({
      isAxiosError: true,
      response: { status: 503, data: { error: { code: "llm_unavailable", message: "No language model is configured.", details: null, request_id: "r" } } },
    });
    renderApp("/workspace", { signedIn: true });
    fireEvent.click(await screen.findByRole("button", { name: /Draft and send an email/ }));
    fireEvent.click(screen.getByRole("button", { name: /Plan with agent/ }));
    await waitFor(() => expect(screen.getByText(/No language model is configured/)).toBeTruthy());
  });
});
