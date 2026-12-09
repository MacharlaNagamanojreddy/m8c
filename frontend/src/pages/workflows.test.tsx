import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { api } from "../services/api";
import { renderApp, TEST_USER } from "../test/render";
import type { Workflow, WorkflowEvent, WorkflowStep } from "../types/api";

const WF: Workflow = {
  id: "11111111-1111-4111-8111-111111111111",
  title: "Follow up with Acme",
  workflow_type: "email_draft",
  status: "draft",
  request: "Draft a follow-up email to Acme about the delayed shipment",
  plan: null,
  result: null,
  error: null,
  steps: [],
  created_at: "2026-12-09T10:00:00Z",
  updated_at: "2026-12-09T10:00:00Z",
  started_at: null,
  completed_at: null,
};

const CREATED: WorkflowEvent = {
  id: 1,
  step_id: null,
  event_type: "workflow.created",
  message: "Workflow created from your request.",
  data: null,
  created_at: "2026-12-09T10:00:00Z",
};

let workflow: Workflow;
let events: WorkflowEvent[];

beforeEach(() => {
  localStorage.clear();
  workflow = { ...WF };
  events = [CREATED];
  vi.spyOn(api, "get").mockImplementation(async (url: string) => {
    if (url === "/auth/me") return { data: TEST_USER };
    if (url === "/workflows") return { data: { items: [workflow], total: 1, limit: 15, offset: 0 } };
    if (url === `/workflows/${WF.id}`) return { data: workflow };
    if (url === `/workflows/${WF.id}/events`) return { data: events };
    throw new Error(`unexpected GET ${url}`);
  });
});
afterEach(() => vi.restoreAllMocks());

describe("Workflows", () => {
  it("lists workflows with their status", async () => {
    renderApp("/workflows", { signedIn: true });
    const link = await screen.findByRole("link", { name: /follow up with acme/i }, { timeout: 5000 });
    expect(within(link).getByText("Draft")).toBeInTheDocument();
  });

  it("creates a workflow and opens its detail page", async () => {
    const post = vi.spyOn(api, "post").mockResolvedValue({ data: WF });
    renderApp("/workflows", { signedIn: true });
    await screen.findByText("Your workflows");

    fireEvent.click(screen.getByRole("button", { name: "Email draft example" }));
    fireEvent.click(screen.getByRole("button", { name: "Create workflow" }));

    expect(await screen.findByRole("heading", { name: "Follow up with Acme" })).toBeInTheDocument();
    expect(post).toHaveBeenCalledWith("/workflows", expect.objectContaining({ workflow_type: "email_draft" }));
  });

  it("shows the request, an honest empty plan, and the timeline", async () => {
    renderApp(`/workflows/${WF.id}`, { signedIn: true });
    expect(await screen.findByText(WF.request)).toBeInTheDocument();
    expect(screen.getByText("No plan yet")).toBeInTheDocument();
    expect(screen.getByText(/Nothing runs yet/)).toBeInTheDocument();
    expect(await screen.findByText("Workflow created from your request.")).toBeInTheDocument();
  });

  it("cancels after confirmation", async () => {
    const post = vi.spyOn(api, "post").mockImplementation(async () => {
      workflow = { ...workflow, status: "cancelled", completed_at: "2026-12-09T11:00:00Z" };
      events = [...events, { ...CREATED, id: 2, event_type: "workflow.cancelled", message: "Workflow cancelled by you." }];
      return { data: workflow };
    });
    renderApp(`/workflows/${WF.id}`, { signedIn: true });
    fireEvent.click(await screen.findByRole("button", { name: "Cancel workflow" }));
    const dialog = await screen.findByRole("dialog", { name: "Cancel this workflow?" });
    fireEvent.click(within(dialog).getByRole("button", { name: "Cancel workflow" }));

    expect(await screen.findByText("Workflow cancelled by you.")).toBeInTheDocument();
    expect(post).toHaveBeenCalledWith(`/workflows/${WF.id}/cancel`);
    await waitFor(() => expect(screen.queryByRole("button", { name: "Cancel workflow" })).not.toBeInTheDocument());
  });

  it("treats another user's or unknown workflow as not found", async () => {
    vi.spyOn(api, "get").mockImplementation(async (url: string) => {
      if (url === "/auth/me") return { data: TEST_USER };
      const { AxiosError, AxiosHeaders } = await import("axios");
      const headers = new AxiosHeaders();
      throw new AxiosError("nf", "ERR", { headers }, null, {
        status: 404,
        statusText: "",
        headers: {},
        config: { headers },
        data: { error: { code: "not_found", message: "Workflow not found." } },
      });
    });
    renderApp(`/workflows/${WF.id}`, { signedIn: true });
    expect(await screen.findByRole("heading", { name: "Page not found" })).toBeInTheDocument();
  });

  it("generates a plan and shows its approval gates and assumptions", async () => {
    const steps: WorkflowStep[] = [
      { id: "s1", position: 0, name: "Draft the email", description: null, agent: "execution", tool_name: "generate_email_draft", depends_on: [], instructions: "Write a polite note.", rationale: "Need wording first.", requires_approval: false, status: "pending", output: null, error: null, attempts: 0, started_at: null, completed_at: null },
      { id: "s2", position: 1, name: "Send the email", description: null, agent: "execution", tool_name: "send_email", depends_on: [0], instructions: "Send the draft.", rationale: "Request asks to send.", requires_approval: true, status: "pending", output: null, error: null, attempts: 0, started_at: null, completed_at: null },
    ];
    const post = vi.spyOn(api, "post").mockImplementation(async () => {
      workflow = {
        ...workflow,
        steps,
        plan: { objective: "Notify Acme", workflow_type: "email_draft", assumptions: ["Acme's contact is known"], open_questions: ["Which date was promised?"], approvals_required: 1, model: "claude-opus-5-5", steps: [] },
      };
      return { data: workflow };
    });
    renderApp(`/workflows/${WF.id}`, { signedIn: true });
    fireEvent.click(await screen.findByRole("button", { name: "Generate plan" }));

    expect(await screen.findByText("Send the email")).toBeInTheDocument();
    expect(post).toHaveBeenCalledWith(`/workflows/${WF.id}/plan`, undefined, expect.objectContaining({ timeout: expect.any(Number) }));
    expect(screen.getByText("Needs your approval")).toBeInTheDocument();
    expect(screen.getByText("1 needs your approval")).toBeInTheDocument();
    expect(screen.getByText("Acme's contact is known")).toBeInTheDocument();
    expect(screen.getByText("Which date was promised?")).toBeInTheDocument();
    expect(screen.getByText(/Nothing has run/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Re-plan" })).toBeInTheDocument();
  });

  it("tells the truth when no model is configured", async () => {
    const { AxiosError, AxiosHeaders } = await import("axios");
    vi.spyOn(api, "post").mockImplementation(async () => {
      const headers = new AxiosHeaders();
      throw new AxiosError("x", "ERR", { headers }, null, {
        status: 503,
        statusText: "",
        headers: {},
        config: { headers },
        data: { error: { code: "llm_not_configured", message: "No language model is configured, so no plan can be generated." } },
      });
    });
    renderApp(`/workflows/${WF.id}`, { signedIn: true });
    fireEvent.click(await screen.findByRole("button", { name: "Generate plan" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("No language model is configured");
    expect(screen.getByText("No plan yet")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Generate plan" })).toBeEnabled();
  });
});
