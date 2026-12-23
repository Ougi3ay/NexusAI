import { apiRequest, setAccessToken } from "@/libs/api/client";
import type {
  LoginPayload,
  RegisterPayload,
  TokenResponse,
  UserResponse,
} from "./types";

export async function login(payload: LoginPayload): Promise<TokenResponse> {
  const data = await apiRequest<TokenResponse>("/api/v1/auth/login", {
    method: "POST",
    body: JSON.stringify(payload),
    skipAuth: true,
    skipRefresh: true,
  });
  setAccessToken(data.access_token);
  return data;
}

export async function registerUser(payload: RegisterPayload): Promise<UserResponse> {
  return apiRequest<UserResponse>("/api/v1/auth/register", {
    method: "POST",
    body: JSON.stringify(payload),
    skipAuth: true,
    skipRefresh: true,
  });
}

export async function fetchCurrentUser(): Promise<UserResponse> {
  return apiRequest<UserResponse>("/api/v1/auth/me", {
    skipRefresh: false,
  });
}

export async function refreshSession(): Promise<TokenResponse> {
  const data = await apiRequest<TokenResponse>("/api/v1/auth/refresh", {
    method: "POST",
    skipAuth: true,
    skipRefresh: true,
  });
  setAccessToken(data.access_token);
  return data;
}

export async function logout(): Promise<void> {
  try {
    await apiRequest<void>("/api/v1/auth/logout", {
      method: "POST",
      skipRefresh: true,
    });
  } finally {
    setAccessToken(null);
  }
}