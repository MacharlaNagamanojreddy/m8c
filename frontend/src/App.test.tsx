import { screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { api } from "./services/api";
import { tokenStore } from "./services/tokenStore";
import { renderApp, TEST_USER } from "./test/render";

function mockGet(routes: Record<string, unknown>) {
  return vi.spyOn(api, "get").mockImplementation(async (url: string) => {
    if (url in routes) {
      const value = routes[url];
      if (value instanceof Error) throw value;
      return { data: value };
    }
    throw new Error(`unexpected GET ${url}`);
  });
}

const READY = {
  status: "ready",
  components: { database: { status: "ok", required: true, latency_ms: 3, detail: null } },
};
const LIVE = { status: "ok", service: "x", version: "0.1.0", environment: "test" };

beforeEach(() => localStorage.clear());
afterEach(() => vi.restoreAllMocks());

describe("App shell (signed in)", () => {
  it("shows live readiness from the API on the dashboard", async () => {
    mockGet({ "/auth/me": TEST_USER, "/health/ready": READY, "/health": LIVE });
    renderApp("/", { signedIn: true });
    expect(await screen.findByText("All systems ready")).toBeInTheDocument();
    expect(screen.getByText("PostgreSQL")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /account menu for ada lovelace/i })).toBeInTheDocument();
  });

  it("reports an unreachable API instead of pretending it is up", async () => {
    mockGet({ "/auth/me": TEST_USER, "/health/ready": new Error("Network Error"), "/health": new Error("x") });
    renderApp("/", { signedIn: true });
    expect(await screen.findByText("API unreachable")).toBeInTheDocument();
  });

  it("renders the built approval center", async () => {
    mockGet({ "/auth/me": TEST_USER, "/approvals": [] });
    renderApp("/approvals", { signedIn: true });
    expect(await screen.findByRole("heading", { name: "Approval Center" })).toBeInTheDocument();
    expect(await screen.findByText("No pending approvals")).toBeInTheDocument();
  });

  it("renders a not-found page for unknown routes", async () => {
    mockGet({ "/auth/me": TEST_USER });
    renderApp("/nope", { signedIn: true });
    expect(await screen.findByRole("heading", { name: "Page not found" })).toBeInTheDocument();
  });
});

describe("route guards", () => {
  it("sends signed-out visitors to the login page", async () => {
    renderApp("/approvals");
    expect(await screen.findByRole("heading", { name: "Sign in" })).toBeInTheDocument();
  });

  it("drops a stored token the API no longer accepts", async () => {
    mockGet({ "/auth/me": new Error("401") });
    renderApp("/", { signedIn: true });
    expect(await screen.findByRole("heading", { name: "Sign in" })).toBeInTheDocument();
    expect(tokenStore.get()).toBeNull();
  });
});
