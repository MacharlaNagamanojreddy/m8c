import type { TokenResponse, User } from "../types/api";
import { api, toApiError } from "./api";

export interface RegisterInput {
  email: string;
  full_name: string;
  password: string;
}

export async function login(email: string, password: string): Promise<TokenResponse> {
  try {
    const { data } = await api.post<TokenResponse>("/auth/login", { email, password });
    return data;
  } catch (error) {
    throw toApiError(error);
  }
}

export async function register(input: RegisterInput): Promise<TokenResponse> {
  try {
    const { data } = await api.post<TokenResponse>("/auth/register", input);
    return data;
  } catch (error) {
    throw toApiError(error);
  }
}

export async function fetchMe(): Promise<User> {
  try {
    const { data } = await api.get<User>("/auth/me");
    return data;
  } catch (error) {
    throw toApiError(error);
  }
}
