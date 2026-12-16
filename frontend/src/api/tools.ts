import { apiRequest } from "./client";

export type ToolRiskLevel = "low" | "medium" | "high" | "critical";

export interface ToolPermissionPolicy {
  risk_level: ToolRiskLevel;
  requires_approval: boolean;
  allowed_roles: string[];
}

export interface ToolMetadata {
  name: string;
  description: string;
  input_schema: Record<string, unknown>;
  output_schema: Record<string, unknown>;
  permission_policy: ToolPermissionPolicy;
  timeout_seconds: number;
}

export interface ToolExecutionRequest {
  tool_name: string;
  arguments: Record<string, unknown>;
  approved: boolean;
  timeout_seconds?: number | null;
}

export interface ToolExecutionResult {
  tool_name: string;
  status: "success" | "denied" | "approval_required" | "timeout" | "error";
  output: Record<string, unknown> | null;
  error: string | null;
  duration_ms: number;
  audit_log_id: string | null;
}

export async function listTools(): Promise<ToolMetadata[]> {
  return apiRequest<ToolMetadata[]>("/api/v1/tools", {
    method: "GET",
  });
}

export async function executeTool(
  payload: ToolExecutionRequest,
): Promise<ToolExecutionResult> {
  return apiRequest<ToolExecutionResult>("/api/v1/tools/execute", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}