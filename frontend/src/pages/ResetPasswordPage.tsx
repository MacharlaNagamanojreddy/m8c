import { useState, type FormEvent } from "react";
import { Link, useLocation } from "react-router";

import FormAlert from "../components/FormAlert";
import TextField from "../components/TextField";
import { Button } from "../components/ui";
import { useAuth } from "../hooks/useAuth";
import AuthLayout from "../layouts/AuthLayout";
import { toApiError } from "../services/api";
import { resetPassword } from "../services/auth";

export default function ResetPasswordPage() {
  const token = new URLSearchParams(useLocation().hash.slice(1)).get("token");
  const { logout } = useAuth();
  const [password, setPassword] = useState("");
  const [done, setDone] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      await resetPassword(token!, password);
      logout(); // every earlier session is now invalid, this one included
      setDone(true);
    } catch (err) {
      const apiError = toApiError(err);
      setError(
        apiError.code === "validation_error"
          ? "Use at least 8 characters with a letter and a number."
          : apiError.message,
      );
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <AuthLayout
      title="Choose a new password"
      subtitle="At least 8 characters, with a letter and a number."
    >
      {!token && (
        <FormAlert>This link is incomplete. Request a new one.</FormAlert>
      )}
      {error && <FormAlert>{error}</FormAlert>}
      {done ? (
        <FormAlert tone="info">
          Your password has been changed. Sign in with the new one.
        </FormAlert>
      ) : (
        <form onSubmit={onSubmit} className="space-y-4" noValidate>
          <TextField
            label="New password"
            type="password"
            autoComplete="new-password"
            required
            value={password}
            onChange={(e) => setPassword(e.target.value)}
          />
          <Button
            type="submit"
            variant="primary"
            className="w-full justify-center py-2"
            disabled={submitting || !token || !password}
          >
            {submitting ? "Saving…" : "Change password"}
          </Button>
        </form>
      )}
      <p className="mt-6 text-center text-sm text-ink-muted">
        <Link to="/login" className="font-medium text-link hover:underline">
          Back to sign in
        </Link>
      </p>
    </AuthLayout>
  );
}
