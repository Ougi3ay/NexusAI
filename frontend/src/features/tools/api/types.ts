export interface ToolSpec {
  name: string;
  description: string;
  input_schema: Record<string, unknown>;
  requires_approval: boolean;
  timeout_seconds: number;
}

export interface ToolCallRequest {
  name: string;
  arguments?: Record<string, unknown>;
  run_id?: string | null;
}

export interface ToolCallResult {
  tool_name: string;
  ok: boolean;
  output?: unknown;
  error?: string | null;
  duration_ms: number;
}