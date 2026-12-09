import { createContext } from "react";

import type { RegisterInput } from "../services/auth";
import type { User } from "../types/api";

export type AuthStatus = "loading" | "authenticated" | "anonymous";

export interface AuthContextValue {
  status: AuthStatus;
  user: User | null;
  login: (email: string, password: string) => Promise<void>;
  register: (input: RegisterInput) => Promise<void>;
  logout: () => void;
  /** Set when the session ended on its own (expired token), for a one-time notice. */
  sessionExpired: boolean;
}

export const AuthContext = createContext<AuthContextValue | null>(null);
