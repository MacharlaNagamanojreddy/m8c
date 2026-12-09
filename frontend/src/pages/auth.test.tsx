import { fireEvent, screen, waitFor } from "@testing-library/react";
import { AxiosError, AxiosHeaders } from "axios";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { api } from "../services/api";
import { tokenStore } from "../services/tokenStore";
import { renderApp, TEST_USER } from "../test/render";

const TOKEN = { access_token: "jwt-123", token_type: "bearer", expires_in: 3600, user: TEST_USER };

function axiosError(status: number, body: unknown): AxiosError {
  const headers = new AxiosHeaders();
  return new AxiosError("Request failed", "ERR_BAD_REQUEST", { headers }, null, {
    status,
    statusText: "",
    headers: {},
    config: { headers },
    data: body,
  });
}

function stubDashboard() {
  vi.spyOn(api, "get").mockImplementation(async (url: string) => {
    if (url === "/health/ready") return { data: { status: "ready", components: {} } };
    return { data: { status: "ok", service: "x", version: "0.1.0", environment: "test" } };
  });
}

function fill(label: RegExp, value: string) {
  fireEvent.change(screen.getByLabelText(label), { target: { value } });
}

beforeEach(() => localStorage.clear());
afterEach(() => vi.restoreAllMocks());

describe("login", () => {
  it("signs in, stores the token and opens the dashboard", async () => {
    stubDashboard();
    const post = vi.spyOn(api, "post").mockResolvedValue({ data: TOKEN });
    renderApp("/login");

    fill(/^email$/i, "ada@example.com");
    fill(/^password$/i, "Correct-horse-42");
    fireEvent.click(screen.getByRole("button", { name: "Sign in" }));

    expect(await screen.findByRole("heading", { name: /welcome back, ada/i })).toBeInTheDocument();
    expect(post).toHaveBeenCalledWith("/auth/login", { email: "ada@example.com", password: "Correct-horse-42" });
    expect(tokenStore.get()).toBe("jwt-123");
  });

  it("shows the server's message on bad credentials and stays on the page", async () => {
    vi.spyOn(api, "post").mockRejectedValue(
      axiosError(401, { error: { code: "invalid_credentials", message: "Incorrect email or password." } }),
    );
    renderApp("/login");
    fill(/^email$/i, "ada@example.com");
    fill(/^password$/i, "wrong");
    fireEvent.click(screen.getByRole("button", { name: "Sign in" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("Incorrect email or password.");
    expect(tokenStore.get()).toBeNull();
  });
});

describe("register", () => {
  it("validates before calling the API", async () => {
    const post = vi.spyOn(api, "post");
    renderApp("/register");
    fill(/full name/i, "Ada");
    fill(/work email/i, "not-an-email");
    fill(/^password$/i, "lettersonly");
    fireEvent.click(screen.getByRole("button", { name: "Create account" }));

    expect(await screen.findByText("Enter a valid email address.")).toBeInTheDocument();
    expect(screen.getByText("Include at least one letter and one number.")).toBeInTheDocument();
    expect(post).not.toHaveBeenCalled();
  });

  it("shows a duplicate email next to the email field", async () => {
    vi.spyOn(api, "post").mockRejectedValue(
      axiosError(409, { error: { code: "conflict", message: "An account with this email already exists." } }),
    );
    renderApp("/register");
    fill(/full name/i, "Ada Lovelace");
    fill(/work email/i, "ada@example.com");
    fill(/^password$/i, "Analytical-1843");
    fireEvent.click(screen.getByRole("button", { name: "Create account" }));

    await waitFor(() => expect(screen.getByLabelText(/work email/i)).toHaveAttribute("aria-invalid", "true"));
    expect(screen.getByText("An account with this email already exists.")).toBeInTheDocument();
  });

  it("creates the account and signs in", async () => {
    stubDashboard();
    vi.spyOn(api, "post").mockResolvedValue({ data: TOKEN });
    renderApp("/register");
    fill(/full name/i, "Ada Lovelace");
    fill(/work email/i, "ada@example.com");
    fill(/^password$/i, "Analytical-1843");
    fireEvent.click(screen.getByRole("button", { name: "Create account" }));
    expect(await screen.findByRole("heading", { name: /welcome back, ada/i })).toBeInTheDocument();
  });
});
