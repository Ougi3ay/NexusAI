import { apiRequest, setAccessToken } from "./client";

export interface LoginPayload {
  email: string;
  password: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
}

export async function login(payload: LoginPayload): Promise<TokenResponse> {
  const data = await apiRequest<TokenResponse>("/api/v1/auth/login", {
    method: "POST",
    body: JSON.stringify(payload),
  });
  setAccessToken(data.access_token);
  return data;
}

export async function refreshSession(): Promise<TokenResponse> {
  const data = await apiRequest<TokenResponse>("/api/v1/auth/refresh", {
    method: "POST",
  });
  setAccessToken(data.access_token);
  return data;
}