import { useCallback, useEffect, useMemo, useState, type ReactNode } from "react";

import { SESSION_EXPIRED_EVENT } from "../services/api";
import * as authApi from "../services/auth";
import { tokenStore } from "../services/tokenStore";
import type { TokenResponse, User } from "../types/api";
import { AuthContext, type AuthContextValue, type AuthStatus } from "./context";

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [status, setStatus] = useState<AuthStatus>(() => (tokenStore.get() ? "loading" : "anonymous"));
  const [sessionExpired, setSessionExpired] = useState(false);

  // Restore the session on load: the stored token is only trusted once /me accepts it.
  useEffect(() => {
    if (status !== "loading") return;
    let cancelled = false;
    authApi
      .fetchMe()
      .then((me) => {
        if (cancelled) return;
        setUser(me);
        setStatus("authenticated");
      })
      .catch(() => {
        if (cancelled) return;
        tokenStore.clear();
        setStatus("anonymous");
      });
    return () => {
      cancelled = true;
    };
  }, [status]);

  useEffect(() => {
    const onExpired = () => {
      setUser(null);
      setStatus("anonymous");
      setSessionExpired(true);
    };
    window.addEventListener(SESSION_EXPIRED_EVENT, onExpired);
    return () => window.removeEventListener(SESSION_EXPIRED_EVENT, onExpired);
  }, []);

  const accept = useCallback((res: TokenResponse) => {
    tokenStore.set(res.access_token, res.expires_in);
    setUser(res.user);
    setStatus("authenticated");
    setSessionExpired(false);
  }, []);

  const value = useMemo<AuthContextValue>(
    () => ({
      status,
      user,
      sessionExpired,
      login: async (email, password) => accept(await authApi.login(email, password)),
      register: async (input) => accept(await authApi.register(input)),
      logout: () => {
        tokenStore.clear();
        setUser(null);
        setStatus("anonymous");
        setSessionExpired(false);
      },
    }),
    [status, user, sessionExpired, accept],
  );

  return <AuthContext value={value}>{children}</AuthContext>;
}
