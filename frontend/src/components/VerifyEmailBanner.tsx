import { useState } from "react";

import { toApiError } from "../services/api";
import { resendVerification } from "../services/auth";

export default function VerifyEmailBanner() {
  const [note, setNote] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function resend() {
    setBusy(true);
    try {
      setNote((await resendVerification()).message);
    } catch (err) {
      setNote(toApiError(err).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div
      role="status"
      className="mx-3 mt-3 flex flex-wrap items-center gap-3 rounded-2xl border border-warning/30 bg-warning/10 px-4 py-2.5 text-sm lg:mx-4"
    >
      <span>
        Verify your email to run workflows and change things. Open the link we
        sent you.
      </span>
      <button
        type="button"
        onClick={resend}
        disabled={busy}
        className="font-medium text-link hover:underline disabled:opacity-50"
      >
        Send it again
      </button>
      {note && <span className="text-ink-muted">{note}</span>}
    </div>
  );
}
