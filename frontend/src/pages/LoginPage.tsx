import { useState, type FormEvent } from "react";
import { Link, useLocation, useNavigate } from "react-router";

import FormAlert from "../components/FormAlert";
import TextField from "../components/TextField";
import { Button } from "../components/ui";
import { useAuth } from "../hooks/useAuth";
import AuthLayout from "../layouts/AuthLayout";
import { toApiError } from "../services/api";

export default function LoginPage() {
  const { login, sessionExpired } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const from = (location.state as { from?: string } | null)?.from ?? "/";

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      await login(email, password);
      navigate(from, { replace: true });
    } catch (err) {
      const apiError = toApiError(err);
      setError(apiError.code === "validation_error" ? "Enter a valid email and password." : apiError.message);
      setSubmitting(false);
    }
  }

  return (
    <AuthLayout title="Sign in" subtitle="Welcome back. Sign in to your workspace.">
      {sessionExpired && !error && <FormAlert tone="info">Your session ended. Sign in again to continue.</FormAlert>}
      {error && <FormAlert>{error}</FormAlert>}
      <form onSubmit={onSubmit} className="space-y-4" noValidate>
        <TextField
          label="Email"
          type="email"
          autoComplete="email"
          required
          value={email}
          onChange={(e) => setEmail(e.target.value)}
        />
        <TextField
          label="Password"
          type="password"
          autoComplete="current-password"
          required
          value={password}
          onChange={(e) => setPassword(e.target.value)}
        />
        <p className="text-right text-sm">
          <Link to="/forgot-password" className="text-link hover:underline">
            Forgot password?
          </Link>
        </p>
        <Button type="submit" variant="primary" className="w-full justify-center py-2" disabled={submitting || !email || !password}>
          {submitting ? "Signing in…" : "Sign in"}
        </Button>
      </form>
      <p className="mt-6 text-center text-sm text-ink-muted">
        New here?{" "}
        <Link to="/register" className="font-medium text-link hover:underline">
          Create an account
        </Link>
      </p>
    </AuthLayout>
  );
}
