import { render } from "@testing-library/react";
import { MemoryRouter } from "react-router";

import App from "../App";
import { AuthProvider } from "../auth/AuthProvider";
import { tokenStore } from "../services/tokenStore";
import { ThemeProvider } from "../theme/ThemeProvider";
import type { User } from "../types/api";

export const TEST_USER: User = {
  id: "8b2b6f0e-0000-4000-8000-000000000001",
  email: "ada@example.com",
  full_name: "Ada Lovelace",
  role: "user",
  is_active: true,
  created_at: "2026-12-09T10:00:00Z",
  last_login_at: null,
  email_verified: true,
  needs_verification: false,
};

/** Render the full app at ``path``; ``signedIn`` stores a token so /me is attempted. */
export function renderApp(path: string, { signedIn = false } = {}) {
  if (signedIn) tokenStore.set("test-token", 3600);
  return render(
    <ThemeProvider>
      <MemoryRouter initialEntries={[path]}>
        <AuthProvider>
          <App />
        </AuthProvider>
      </MemoryRouter>
    </ThemeProvider>,
  );
}
