import { useState } from "react";
import { useLocation } from "react-router";

import FormAlert from "../components/FormAlert";
import { Button } from "../components/ui";
import AuthLayout from "../layouts/AuthLayout";
import { toApiError } from "../services/api";
import { verifyEmail } from "../services/auth";

export default function VerifyEmailPage() {
  const token = new URLSearchParams(useLocation().hash.slice(1)).get("token");
  const [done, setDone] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  // A button, not an automatic call: mail scanners that open links must not use the link up.
  async function verify() {
    setError(null);
    setSubmitting(true);
    try {
      await verifyEmail(token!);
      setDone(true);
    } catch (err) {
      setError(toApiError(err).message);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <AuthLayout
      title="Verify your email"
      subtitle="Confirm that this address is yours."
    >
      {!token && (
        <FormAlert>This link is incomplete. Request a new one.</FormAlert>
      )}
      {error && <FormAlert>{error}</FormAlert>}
      {done ? (
        <>
          <FormAlert tone="info">Your email is verified.</FormAlert>
          {/* A full load, so the signed-in session picks up the new state. */}
          <a
            href="/"
            className="btn-primary block rounded-xl px-4 py-2 text-center text-sm font-medium"
          >
            Continue to M8C
          </a>
        </>
      ) : (
        <Button
          variant="primary"
          className="w-full justify-center py-2"
          onClick={verify}
          disabled={!token || submitting}
        >
          {submitting ? "Verifying…" : "Verify my email"}
        </Button>
      )}
    </AuthLayout>
  );
}
