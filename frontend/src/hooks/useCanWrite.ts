import { useAuth } from "./useAuth";

/** Viewers and unverified accounts are read-only: the API refuses their changes, and the UI disables the controls up front. */
export function useCanWrite(): boolean {
  const { user } = useAuth();
  return user?.role !== "viewer" && !user?.needs_verification;
}

export const READ_ONLY_HINT = "Your account is read-only.";
