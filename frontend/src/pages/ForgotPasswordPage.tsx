import { useState, type FormEvent } from "react";
import { Link } from "react-router";

import FormAlert from "../components/FormAlert";
import TextField from "../components/TextField";
import { Button } from "../components/ui";
import AuthLayout from "../layouts/AuthLayout";
import { toApiError } from "../services/api";
import { forgotPassword } from "../services/auth";

export default function ForgotPasswordPage() {
  const [email, setEmail] = useState("");
  const [sent, setSent] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      setSent((await forgotPassword(email)).message);
    } catch (err) {
      const apiError = toApiError(err);
      setError(
        apiError.code === "validation_error"
          ? "Enter a valid email."
          : apiError.message,
      );
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <AuthLayout
      title="Forgot password"
      subtitle="We will email you a link to choose a new one."
    >
      {sent && <FormAlert tone="info">{sent}</FormAlert>}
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
        <Button
          type="submit"
          variant="primary"
          className="w-full justify-center py-2"
          disabled={submitting || !email}
        >
          {submitting ? "Sending…" : "Send reset link"}
        </Button>
      </form>
      <p className="mt-6 text-center text-sm text-ink-muted">
        <Link to="/login" className="font-medium text-link hover:underline">
          Back to sign in
        </Link>
      </p>
    </AuthLayout>
  );
}
