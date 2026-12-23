import type { ApiRequestOptions, AuthHooks } from "./types";

const RAW_API_BASE_URL =
  (import.meta.env.VITE_API_BASE_URL as string | undefined) ?? "http://localhost:8000";
const API_BASE_URL = RAW_API_BASE_URL.replace(/\/+$/, "");

export class ApiError extends Error {
  status: number;
  requestId?: string;
  detail?: unknown;

  constructor(message: string, status: number, requestId?: string, detail?: unknown) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.requestId = requestId;
    this.detail = detail;
  }
}

let accessToken: string | null = null;
let refreshPromise: Promise<string | null> | null = null;
let refreshHandler: (() => Promise<string | null>) | null = null;
let unauthorizedHandler: (() => void) | null = null;

export function setAccessToken(token: string | null): void {
  accessToken = token;
}

export function getAccessToken(): string | null {
  return accessToken;
}

export function getApiBaseUrl(): string {
  return API_BASE_URL;
}

export function buildApiUrl(path: string): string {
  const normalizedPath = path.startsWith("/") ? path : `/${path}`;
  return `${API_BASE_URL}${normalizedPath}`;
}

export function configureAuthHooks(hooks: AuthHooks): void {
  refreshHandler = hooks.refresh;
  unauthorizedHandler = hooks.onUnauthorized ?? null;
}

function formatErrorDetail(detail: unknown, status: number): string {
  if (typeof detail === "string" && detail.trim()) {
    return detail;
  }
  if (Array.isArray(detail)) {
    const msgs = detail
      .map((item) =>
        typeof item === "object" && item !== null && "msg" in item
          ? String((item as { msg: unknown }).msg)
          : null,
      )
      .filter((m): m is string => Boolean(m));
    if (msgs.length > 0) return msgs.join("; ");
  }
  return `Request failed with status ${status}`;
}

export async function runSingleFlightRefresh(): Promise<string | null> {
  if (!refreshHandler) return null;
  if (!refreshPromise) {
    refreshPromise = refreshHandler().finally(() => {
      refreshPromise = null;
    });
  }
  return refreshPromise;
}

export function notifyUnauthorized(): void {
  setAccessToken(null);
  unauthorizedHandler?.();
}

export async function parseErrorResponse(response: Response): Promise<ApiError> {
  const requestId = response.headers.get("X-Request-ID") ?? undefined;
  let detail: unknown;
  let message = `Request failed with status ${response.status}`;

  try {
    const errBody = (await response.json()) as { detail?: unknown; message?: unknown };
    detail = errBody.detail ?? errBody.message;
    message = formatErrorDetail(detail, response.status);
  } catch {
    // Ignore non-JSON error body
  }

  return new ApiError(message, response.status, requestId, detail);
}

export type { ApiRequestOptions, AuthHooks };

export async function apiRequest<T>(
  path: string,
  options: ApiRequestOptions = {},
): Promise<T> {
  const { skipAuth = false, skipRefresh = false, ...init } = options;
  const url = buildApiUrl(path);

  const buildHeaders = (token: string | null): Headers => {
    const headers = new Headers(init.headers);
    if (
      !headers.has("Content-Type") &&
      init.body !== undefined &&
      !(init.body instanceof FormData)
    ) {
      headers.set("Content-Type", "application/json");
    }
    if (!headers.has("X-Request-ID")) {
      headers.set("X-Request-ID", crypto.randomUUID());
    }
    if (!skipAuth && token) {
      headers.set("Authorization", `Bearer ${token}`);
    }
    return headers;
  };

  const execute = () =>
    fetch(url, {
      ...init,
      headers: buildHeaders(accessToken),
      credentials: "include",
    });

  let response = await execute();

  const isAuthEndpoint =
    path.startsWith("/api/v1/auth/login") || path.startsWith("/api/v1/auth/refresh");

  if (response.status === 401 && !skipRefresh && !isAuthEndpoint) {
    const nextToken = await runSingleFlightRefresh();
    if (nextToken) {
      response = await execute();
    } else {
      notifyUnauthorized();
    }
  }

  if (!response.ok) {
    throw await parseErrorResponse(response);
  }

  if (response.status === 204) {
    return undefined as T;
  }

  return (await response.json()) as T;
}