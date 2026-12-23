export type HttpMethod = "GET" | "POST" | "PUT" | "PATCH" | "DELETE";

export interface ValidationErrorItem {
  loc: Array<string | number>;
  msg: string;
  type: string;
  input?: unknown;
  ctx?: Record<string, unknown>;
}

export interface HttpValidationError {
  detail: ValidationErrorItem[] | string;
}

export interface ApiRequestOptions extends RequestInit {
  skipAuth?: boolean;
  skipRefresh?: boolean;
}

export type StreamEventKind =
  | "reasoning"
  | "delta"
  | "tool_call"
  | "usage"
  | "done"
  | "error"
  | "message";

export interface SseEvent<TData = string> {
  event: StreamEventKind | (string & {});
  data: TData;
  id?: string;
}

export interface SseOptions {
  method?: "GET" | "POST";
  body?: unknown;
  signal?: AbortSignal;
  skipAuth?: boolean;
  skipRefresh?: boolean;
  onData?: (data: string) => void;
  onEvent?: (event: SseEvent) => void;
}

export interface AuthHooks {
  refresh: () => Promise<string | null>;
  onUnauthorized?: () => void;
}