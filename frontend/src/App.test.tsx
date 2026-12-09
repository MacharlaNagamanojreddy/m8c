import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";

import App from "./App";
import { api } from "./services/api";

function renderAt(path: string) {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <App />
    </MemoryRouter>,
  );
}

afterEach(() => vi.restoreAllMocks());

describe("App shell", () => {
  it("shows live readiness from the API on the dashboard", async () => {
    vi.spyOn(api, "get").mockImplementation(async (url: string) => {
      if (url === "/health/ready") {
        return {
          data: {
            status: "ready",
            components: { database: { status: "ok", required: true, latency_ms: 3, detail: null } },
          },
        };
      }
      return { data: { status: "ok", service: "x", version: "0.1.0", environment: "test" } };
    });

    renderAt("/");
    expect(await screen.findByText("All systems ready")).toBeInTheDocument();
    expect(screen.getByText("PostgreSQL")).toBeInTheDocument();
  });

  it("reports an unreachable API instead of pretending it is up", async () => {
    vi.spyOn(api, "get").mockRejectedValue(new Error("Network Error"));
    renderAt("/");
    expect(await screen.findByText("API unreachable")).toBeInTheDocument();
  });

  it("marks unbuilt pages with their milestone", () => {
    renderAt("/approvals");
    expect(screen.getByRole("heading", { name: "Approval Center" })).toBeInTheDocument();
    expect(screen.getByText("Milestone 7")).toBeInTheDocument();
  });

  it("renders a not-found page for unknown routes", () => {
    renderAt("/nope");
    expect(screen.getByRole("heading", { name: "Page not found" })).toBeInTheDocument();
  });
});
