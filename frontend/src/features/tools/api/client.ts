import { apiRequest } from "@/libs/api/client";
import type { ToolCallRequest, ToolCallResult, ToolSpec } from "./types";

export async function listTools(): Promise<ToolSpec[]> {
  return apiRequest<ToolSpec[]>("/api/v1/tools", {
    method: "GET",
  });
}

export async function executeTool(payload: ToolCallRequest): Promise<ToolCallResult> {
  return apiRequest<ToolCallResult>("/api/v1/tools/execute", {
    method: "POST",
    body: JSON.stringify({
      arguments: {},
      ...payload,
    }),
  });
}