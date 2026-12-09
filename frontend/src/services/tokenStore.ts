/**
 * Access-token storage.
 *
 * The token is kept in localStorage so a reload keeps the session. Trade-off: script
 * injected into the page could read it, so the token is short-lived (60 min by default)
 * and React's escaping plus a strict CSP in production are the defence. An httpOnly
 * cookie with CSRF protection is the alternative if the threat model requires it.
 */
const KEY = "aba.access_token";
const EXPIRES_KEY = "aba.access_token_expires_at";

export const tokenStore = {
  get(): string | null {
    const token = localStorage.getItem(KEY);
    const expiresAt = Number(localStorage.getItem(EXPIRES_KEY) ?? 0);
    if (!token || Date.now() >= expiresAt) {
      if (token) tokenStore.clear();
      return null;
    }
    return token;
  },
  set(token: string, expiresInSeconds: number): void {
    localStorage.setItem(KEY, token);
    localStorage.setItem(EXPIRES_KEY, String(Date.now() + expiresInSeconds * 1000));
  },
  clear(): void {
    localStorage.removeItem(KEY);
    localStorage.removeItem(EXPIRES_KEY);
  },
};
