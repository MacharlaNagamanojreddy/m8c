import { fireEvent, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { api } from "../services/api";
import { renderApp, TEST_USER } from "../test/render";

beforeEach(() => localStorage.clear());
afterEach(() => vi.restoreAllMocks());

describe("Password reset and email verification", () => {
  it("links from sign-in to the forgot-password form and sends the address", async () => {
    const post = vi
      .spyOn(api, "post")
      .mockResolvedValue({ data: { message: "A reset link is on its way." } });
    renderApp("/login");
    fireEvent.click(
      await screen.findByRole("link", { name: "Forgot password?" }),
    );
    fireEvent.change(await screen.findByLabelText("Email"), {
      target: { value: "ada@example.com" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Send reset link" }));
    expect(
      await screen.findByText("A reset link is on its way."),
    ).toBeInTheDocument();
    expect(post).toHaveBeenCalledWith("/auth/forgot-password", {
      email: "ada@example.com",
    });
  });

  it("sends the token from the link with the new password", async () => {
    const post = vi.spyOn(api, "post").mockResolvedValue({ data: undefined });
    renderApp("/reset-password#token=abc123def456");
    fireEvent.change(await screen.findByLabelText("New password"), {
      target: { value: "Another-horse-77" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Change password" }));
    expect(
      await screen.findByText(/password has been changed/),
    ).toBeInTheDocument();
    expect(post).toHaveBeenCalledWith("/auth/reset-password", {
      token: "abc123def456",
      password: "Another-horse-77",
    });
  });

  it("verifies only when the button is pressed", async () => {
    const post = vi.spyOn(api, "post").mockResolvedValue({ data: undefined });
    renderApp("/verify-email#token=abc123def456");
    const button = await screen.findByRole("button", {
      name: "Verify my email",
    });
    expect(post).not.toHaveBeenCalled();
    fireEvent.click(button);
    await waitFor(() =>
      expect(post).toHaveBeenCalledWith("/auth/verify-email", {
        token: "abc123def456",
      }),
    );
    expect(
      await screen.findByText("Your email is verified."),
    ).toBeInTheDocument();
  });

  it("keeps an unverified account read-only and offers to resend the link", async () => {
    vi.spyOn(api, "get").mockImplementation(async (url: string) => {
      if (url === "/auth/me")
        return {
          data: {
            ...TEST_USER,
            email_verified: false,
            needs_verification: true,
          },
        };
      return { data: { items: [], total: 0, limit: 20, offset: 0 } };
    });
    const post = vi
      .spyOn(api, "post")
      .mockResolvedValue({ data: { message: "Sent again." } });
    renderApp("/tasks", { signedIn: true });
    expect(
      await screen.findByRole("button", { name: /New task/ }),
    ).toBeDisabled();
    fireEvent.click(screen.getByRole("button", { name: "Send it again" }));
    expect(await screen.findByText("Sent again.")).toBeInTheDocument();
    expect(post).toHaveBeenCalledWith("/auth/resend-verification", undefined);
  });
});
